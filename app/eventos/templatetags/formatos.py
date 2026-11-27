from decimal import Decimal

from django import template

register = template.Library()


@register.filter
def brl(valor):
    """1234.5 -> 'R$ 1.234,50'"""
    if valor is None:
        return ""
    texto = f"{Decimal(valor):,.2f}"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


@register.filter
def status_css(status):
    return {"Pago": "ok", "Pendente": "espera", "Cancelado": "off", "Reembolsado": "off"}.get(status, "")
