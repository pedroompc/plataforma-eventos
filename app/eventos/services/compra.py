"""
Serviço de compra de ingressos — o coração das regras de negócio.

Requisitos da apresentação atendidos aqui:
  * Transação: compra, itens e participação são gravados juntos (atomic).
  * Concorrência: SELECT ... FOR UPDATE no evento enfileira compras simultâneas.
  * Capacidade e classificação indicativa: verificadas aqui (mensagem amigável)
    e garantidas também pelos triggers do banco (02-ajustes.sql).
"""
import re
import secrets
from datetime import date, datetime
from decimal import Decimal

from django.db import DatabaseError, transaction
from django.db.models import Sum

from .. import choices
from ..models import CompraPagamento, Evento, Ingresso, Participa, Participante, Tem


class CompraError(Exception):
    """Erro de regra de negócio com mensagem pronta para o usuário."""


def normalizar_cpf(cpf: str) -> str:
    """'12345678900' ou '123.456.789-00' -> '123.456.789-00'."""
    digitos = re.sub(r"\D", "", cpf or "")
    if len(digitos) != 11:
        raise CompraError("CPF inválido. Informe os 11 dígitos.")
    return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"


def vagas_vendidas(evento: Evento) -> int:
    total = Tem.objects.filter(
        ingresso__evento=evento, compra__status_compra__in=choices.STATUS_OCUPAM_VAGA
    ).aggregate(t=Sum("quantidade"))["t"]
    return total or 0


def vagas_restantes(evento: Evento) -> int:
    return max(evento.local.capacidade_maxima - vagas_vendidas(evento), 0)


def idade_em(nascimento: date, data: date) -> int:
    return data.year - nascimento.year - ((data.month, data.day) < (nascimento.month, nascimento.day))


def _gerar_cod_pg() -> str:
    while True:
        codigo = "PG" + secrets.token_hex(8).upper()  # 18 caracteres, imprevisível
        if not CompraPagamento.objects.filter(cod_pg=codigo).exists():
            return codigo


def _obter_participante(cpf: str, nome: str, email: str, data_nasc: date) -> Participante:
    email = (email or "").strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise CompraError("Informe um e-mail válido.")
    existente = Participante.objects.filter(cpf=cpf).first()
    if existente:
        if existente.email.lower() != email:
            raise CompraError("Este CPF já está cadastrado com outro e-mail.")
        return existente
    if Participante.objects.filter(email__iexact=email).exists():
        raise CompraError("Este e-mail já está cadastrado com outro CPF.")
    if not (nome or "").strip():
        raise CompraError("Informe seu nome.")
    return Participante.objects.create(cpf=cpf, nome=nome.strip(), email=email, data_nasc=data_nasc)


def realizar_compra(evento_codigo: int, itens: dict[int, int], nome: str, cpf: str, email: str,
                    data_nasc: date, tipo_pagamento: str) -> CompraPagamento:
    """
    Cria a compra com status 'Pendente'.
    itens = {codigo_do_ingresso: quantidade}
    """
    itens = {int(k): int(v) for k, v in itens.items() if int(v) > 0}
    if not itens:
        raise CompraError("Selecione ao menos um ingresso.")
    cpf = normalizar_cpf(cpf)
    if tipo_pagamento not in dict(choices.TIPOS_PAGAMENTO):
        raise CompraError("Forma de pagamento inválida.")

    try:
        with transaction.atomic():
            # Trava a linha do evento: compras simultâneas do mesmo evento esperam na fila
            evento = Evento.objects.select_for_update().select_related("local").filter(codigo=evento_codigo).first()
            if evento is None:
                raise CompraError("Evento não encontrado.")
            if evento.horario_termino <= datetime.now():
                raise CompraError("Este evento já foi encerrado.")

            ingressos = {i.codigo: i for i in Ingresso.objects.filter(evento=evento, codigo__in=itens)}
            if len(ingressos) != len(itens):
                raise CompraError("Ingresso inválido para este evento.")

            quantidade_total = sum(itens.values())
            restantes = vagas_restantes(evento)
            if quantidade_total > restantes:
                raise CompraError(f"Não há vagas suficientes: restam {restantes} vaga(s) para este evento.")

            minima = choices.idade_minima(evento.classificacao_indicativa)
            if idade_em(data_nasc, evento.horario_inicio.date()) < minima:
                raise CompraError(f"Compra não permitida: a classificação indicativa deste evento é "
                                  f"{evento.classificacao_indicativa}.")

            participante = _obter_participante(cpf, nome, email, data_nasc)

            total = sum((ingressos[c].preco * q for c, q in itens.items()), Decimal("0"))
            compra = CompraPagamento.objects.create(
                valor_total=total, data_hora_compra=datetime.now().replace(microsecond=0),
                status_compra="Pendente", participante=participante,
                tipo_pagamento=tipo_pagamento, cod_pg=_gerar_cod_pg(),
            )
            for codigo, quantidade in itens.items():
                Tem.objects.create(ingresso=ingressos[codigo], compra=compra, quantidade=quantidade)
            if not Participa.objects.filter(participante=participante, evento=evento).exists():
                Participa.objects.create(participante=participante, evento=evento)
            return compra
    except DatabaseError as erro:
        # Ex.: um trigger do banco bloqueou a venda (SQLSTATE 45000)
        mensagem = erro.args[1] if len(erro.args) > 1 else str(erro)
        raise CompraError(f"O banco de dados recusou a compra: {mensagem}") from erro


def _mudar_status(cod_pg: str, de: list[str], para: str) -> CompraPagamento:
    with transaction.atomic():
        compra = CompraPagamento.objects.select_for_update().filter(cod_pg=cod_pg).first()
        if compra is None:
            raise CompraError("Compra não encontrada.")
        if compra.status_compra not in de:
            raise CompraError(f"Esta compra está com status '{compra.status_compra}' e não pode ser alterada.")
        compra.status_compra = para
        compra.save(update_fields=["status_compra"])
        return compra


def confirmar_pagamento(cod_pg: str) -> CompraPagamento:
    """Pagamento simulado aprovado: Pendente -> Pago."""
    return _mudar_status(cod_pg, ["Pendente"], "Pago")


def cancelar_compra(cod_pg: str) -> CompraPagamento:
    """Desistência antes de pagar: Pendente -> Cancelado (libera as vagas)."""
    return _mudar_status(cod_pg, ["Pendente"], "Cancelado")
