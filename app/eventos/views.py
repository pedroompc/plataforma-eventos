from datetime import datetime

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Min, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from . import choices
from .forms import CompraForm, ConsultaForm
from .models import CompraPagamento, Evento
from .services.compra import (CompraError, cancelar_compra, confirmar_pagamento, normalizar_cpf,
                              realizar_compra, vagas_restantes)

MAX_POR_TIPO = 10


def _eventos_base():
    return (Evento.objects.select_related("local", "organizador")
            .annotate(preco_min=Min("ingressos__preco")).order_by("horario_inicio", "codigo"))


def home(request):
    agora = datetime.now()
    proximos = _eventos_base().filter(horario_inicio__gte=agora)[:6]
    por_categoria = dict(Evento.objects.filter(horario_inicio__gte=agora)
                         .values_list("categoria").annotate(n=Count("codigo")))
    categorias = [(c, por_categoria.get(c, 0)) for c, _ in choices.CATEGORIAS]
    return render(request, "eventos/home.html", {"proximos": proximos, "categorias": categorias})


def lista(request):
    g = request.GET
    eventos = _eventos_base()
    if g.get("q"):
        eventos = eventos.filter(nome__icontains=g["q"])
    if g.get("categoria") in dict(choices.CATEGORIAS):
        eventos = eventos.filter(categoria=g["categoria"])
    if g.get("local"):
        eventos = eventos.filter(Q(local__bairro__icontains=g["local"]) | Q(local__logradouro__icontains=g["local"]))
    try:
        if g.get("de"):
            eventos = eventos.filter(horario_inicio__date__gte=g["de"])
        if g.get("ate"):
            eventos = eventos.filter(horario_inicio__date__lte=g["ate"])
    except Exception:
        messages.error(request, "Data inválida no filtro.")
    if not g.get("passados"):
        eventos = eventos.filter(horario_termino__gte=datetime.now())

    pagina = Paginator(eventos, 15).get_page(g.get("pagina"))
    filtros = g.copy()
    filtros.pop("pagina", None)
    return render(request, "eventos/lista.html", {
        "pagina": pagina, "categorias": choices.CATEGORIAS, "f": g, "query_filtros": filtros.urlencode(),
    })


def detalhe(request, codigo):
    evento = get_object_or_404(_eventos_base(), codigo=codigo)
    return render(request, "eventos/detalhe.html", {
        "evento": evento,
        "ingressos": evento.ingressos.all(),
        "vagas": vagas_restantes(evento),
        "encerrado": evento.horario_termino <= datetime.now(),
        "max_por_tipo": range(0, MAX_POR_TIPO + 1),
    })


def _ler_itens(dados, evento):
    itens = {}
    for ingresso in evento.ingressos.all():
        try:
            qtd = int(dados.get(f"qtd_{ingresso.codigo}", 0) or 0)
        except ValueError:
            qtd = 0
        if 0 < qtd <= MAX_POR_TIPO:
            itens[ingresso] = qtd
    return itens


def comprar(request, codigo):
    evento = get_object_or_404(_eventos_base(), codigo=codigo)
    dados = request.POST if request.method == "POST" else request.GET
    itens = _ler_itens(dados, evento)
    if not itens:
        messages.error(request, "Selecione ao menos um ingresso para continuar.")
        return redirect("eventos:detalhe", codigo=codigo)

    form = CompraForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            compra = realizar_compra(evento.codigo, {i.codigo: q for i, q in itens.items()},
                                     nome=d["nome"], cpf=d["cpf"], email=d["email"],
                                     data_nasc=d["data_nasc"], tipo_pagamento=d["tipo_pagamento"])
            return redirect("eventos:pagamento", cod_pg=compra.cod_pg)
        except CompraError as erro:
            form.add_error(None, str(erro))

    linhas = [(i, q, i.preco * q) for i, q in itens.items()]
    return render(request, "eventos/comprar.html", {
        "evento": evento, "form": form, "linhas": linhas, "total": sum(l[2] for l in linhas),
        "bandeiras_debito": choices.BANDEIRAS_DEBITO,
    })


def pagamento(request, cod_pg):
    compra = (CompraPagamento.objects.select_related("participante")
              .prefetch_related("itens__ingresso__evento__local").filter(cod_pg=cod_pg).first())
    if compra is None:
        raise Http404("Compra não encontrada")
    if request.method == "POST":
        try:
            if request.POST.get("acao") == "confirmar":
                confirmar_pagamento(cod_pg)
                messages.success(request, "Pagamento aprovado. Seus ingressos estão garantidos.")
            elif request.POST.get("acao") == "cancelar":
                cancelar_compra(cod_pg)
                messages.info(request, "Compra cancelada. As vagas foram liberadas.")
        except CompraError as erro:
            messages.error(request, str(erro))
        return redirect("eventos:pagamento", cod_pg=cod_pg)

    itens = list(compra.itens.all())
    return render(request, "eventos/pagamento.html", {
        "compra": compra, "itens": itens, "evento": itens[0].ingresso.evento if itens else None,
        "pix_copia_cola": f"00020126SIMULACAO.PLATAFORMA.EVENTOS/{compra.cod_pg}5204000053039865802BR",
    })


def meus_ingressos(request):
    form = ConsultaForm(request.POST or None)
    compras = None
    if request.method == "POST" and form.is_valid():
        try:
            cpf = normalizar_cpf(form.cleaned_data["cpf"])
            compras = (CompraPagamento.objects
                       .filter(participante__cpf=cpf, participante__email__iexact=form.cleaned_data["email"])
                       .prefetch_related("itens__ingresso__evento__local"))
        except CompraError as erro:
            form.add_error("cpf", str(erro))
    return render(request, "eventos/meus_ingressos.html", {"form": form, "compras": compras})
