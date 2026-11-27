"""Área do proprietário da plataforma (Django Admin em /admin/)."""
from django import forms
from django.contrib import admin
from django.db.models import Count
from django.utils.html import format_html, format_html_join

from .models import CompraPagamento, Evento, Ingresso, Local, Organizador, Participante
from .services.compra import vagas_restantes
from .templatetags.formatos import brl

admin.site.site_header = "Plataforma de Eventos — Administração"
admin.site.site_title = "Plataforma de Eventos"
admin.site.index_title = "Painel do proprietário"
admin.site.index_template = "admin/painel.html"


@admin.register(Organizador)
class OrganizadorAdmin(admin.ModelAdmin):
    list_display = ("nome", "cnpj", "total_eventos")
    search_fields = ("nome", "cnpj")

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(n_eventos=Count("eventos"))

    @admin.display(description="eventos", ordering="n_eventos")
    def total_eventos(self, obj):
        return obj.n_eventos


@admin.register(Local)
class LocalAdmin(admin.ModelAdmin):
    list_display = ("logradouro", "bairro", "cep", "capacidade_maxima")
    search_fields = ("logradouro", "bairro", "cep")
    list_filter = ("bairro",)


# ---------- Ingressos (tipos) ----------
class IngressoForm(forms.ModelForm):
    """Descrição e data do evento são preenchidas automaticamente se ficarem vazias."""
    class Meta:
        model = Ingresso
        fields = ("evento_descricao", "preco", "data_evento")
        help_texts = {
            "evento_descricao": "Ex.: “Noite de Frevo - Inteira”. Se digitar só o tipo (Inteira), o nome do evento é acrescentado.",
            "data_evento": "Vazio = data de início do evento.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["data_evento"].required = False


def completar_ingresso(ingresso: Ingresso):
    evento = ingresso.evento
    if not ingresso.data_evento:
        ingresso.data_evento = evento.horario_inicio.date()
    if " - " not in ingresso.evento_descricao:
        ingresso.evento_descricao = f"{evento.nome} - {ingresso.evento_descricao}"


class IngressoInline(admin.TabularInline):
    model = Ingresso
    form = IngressoForm
    extra = 1
    min_num = 0


@admin.register(Ingresso)
class IngressoAdmin(admin.ModelAdmin):
    list_display = ("evento_descricao", "preco", "data_evento", "evento")
    search_fields = ("evento_descricao", "evento__nome")
    autocomplete_fields = ("evento",)
    list_select_related = ("evento",)

    def save_model(self, request, obj, form, change):
        completar_ingresso(obj)
        super().save_model(request, obj, form, change)


# ---------- Eventos ----------
@admin.register(Evento)
class EventoAdmin(admin.ModelAdmin):
    list_display = ("nome", "categoria", "horario_inicio", "local", "classificacao_indicativa", "ocupacao")
    list_filter = ("categoria", "classificacao_indicativa", ("horario_inicio", admin.DateFieldListFilter))
    search_fields = ("nome", "descricao", "local__bairro", "organizador__nome")
    date_hierarchy = "horario_inicio"
    autocomplete_fields = ("local", "organizador")
    list_select_related = ("local",)
    inlines = [IngressoInline]
    fieldsets = (
        (None, {"fields": ("nome", "descricao", "categoria", "classificacao_indicativa")}),
        ("Quando e onde", {"fields": ("horario_inicio", "horario_termino", "local", "organizador")}),
    )

    @admin.display(description="vagas restantes")
    def ocupacao(self, obj):
        return f"{vagas_restantes(obj)} de {obj.local.capacidade_maxima}"

    def save_formset(self, request, form, formset, change):
        for ingresso in formset.save(commit=False):
            completar_ingresso(ingresso)
            ingresso.save()
        for removido in formset.deleted_objects:
            removido.delete()


# ---------- Participantes ----------
@admin.register(Participante)
class ParticipanteAdmin(admin.ModelAdmin):
    list_display = ("nome", "cpf", "email", "data_nasc")
    search_fields = ("nome", "cpf", "email")

    def lookup_allowed(self, lookup, value, request=None):
        # Permite o link "ver participantes" do relatório: ?eventos__codigo=10
        return lookup == "eventos__codigo" or super().lookup_allowed(lookup, value, request)


# ---------- Compras ----------
@admin.register(CompraPagamento)
class CompraAdmin(admin.ModelAdmin):
    list_display = ("codigo", "participante", "valor_total_fmt", "status_compra", "tipo_pagamento", "data_hora_compra")
    list_filter = ("status_compra", "tipo_pagamento", ("data_hora_compra", admin.DateFieldListFilter))
    search_fields = ("cod_pg", "participante__nome", "participante__cpf", "participante__email")
    date_hierarchy = "data_hora_compra"
    list_select_related = ("participante",)
    readonly_fields = ("codigo", "participante", "valor_total", "data_hora_compra", "tipo_pagamento", "cod_pg",
                       "itens_da_compra")
    fields = ("codigo", "cod_pg", "participante", "data_hora_compra", "tipo_pagamento", "valor_total",
              "status_compra", "itens_da_compra")
    actions = ["marcar_pago", "marcar_cancelado", "marcar_reembolsado"]

    def has_add_permission(self, request):
        return False  # compras nascem no site, com seus itens

    @admin.display(description="valor total", ordering="valor_total")
    def valor_total_fmt(self, obj):
        return brl(obj.valor_total)

    @admin.display(description="itens")
    def itens_da_compra(self, obj):
        itens = obj.itens.select_related("ingresso")
        return format_html("<table><tr><th>Ingresso</th><th>Qtd.</th><th>Preço</th><th>Subtotal</th></tr>{}</table>",
                           format_html_join("", "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>",
                                            ((i.ingresso.evento_descricao, i.quantidade, brl(i.ingresso.preco),
                                              brl(i.subtotal)) for i in itens)))

    def _mudar(self, request, queryset, status):
        n = queryset.update(status_compra=status)
        self.message_user(request, f"{n} compra(s) marcada(s) como {status}.")

    @admin.action(description="Marcar como Pago")
    def marcar_pago(self, request, queryset):
        self._mudar(request, queryset, "Pago")

    @admin.action(description="Marcar como Cancelado (libera vagas)")
    def marcar_cancelado(self, request, queryset):
        self._mudar(request, queryset, "Cancelado")

    @admin.action(description="Marcar como Reembolsado (libera vagas)")
    def marcar_reembolsado(self, request, queryset):
        self._mudar(request, queryset, "Reembolsado")
