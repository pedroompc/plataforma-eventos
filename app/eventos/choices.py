"""Valores permitidos — espelham os CHECKs do banco de dados."""

CATEGORIAS = [(c, c) for c in ["Tecnologia", "Wellness", "Palestras", "Cultural", "Artesanato"]]

CLASSIFICACOES = [(c, c) for c in ["Livre", "10 anos", "12 anos", "14 anos", "16 anos", "18 anos"]]

STATUS = [(s, s) for s in ["Pago", "Pendente", "Cancelado", "Reembolsado"]]

# Status que ocupam vaga no evento
STATUS_OCUPAM_VAGA = ["Pago", "Pendente"]

TIPOS_PAGAMENTO = [(t, t) for t in [
    "PIX", "Boleto Bancário",
    "Cartão de Crédito - Visa", "Cartão de Crédito - Mastercard", "Cartão de Crédito - Elo",
    "Cartão de Crédito - American Express", "Cartão de Crédito - Hipercard",
    "Cartão de Débito - Visa", "Cartão de Débito - Mastercard", "Cartão de Débito - Elo",
]]

# Oferecidos no site (a apresentação cita apenas Pix, crédito e débito)
BANDEIRAS_CREDITO = ["Visa", "Mastercard", "Elo", "American Express", "Hipercard"]
BANDEIRAS_DEBITO = ["Visa", "Mastercard", "Elo"]


def idade_minima(classificacao: str) -> int:
    """'Livre' -> 0, '14 anos' -> 14."""
    if classificacao == "Livre":
        return 0
    return int(classificacao.split()[0])


def montar_tipo_pagamento(forma: str, bandeira: str = "") -> str:
    """Converte a escolha do formulário no texto aceito pelo banco."""
    if forma == "pix":
        return "PIX"
    if forma == "credito" and bandeira in BANDEIRAS_CREDITO:
        return f"Cartão de Crédito - {bandeira}"
    if forma == "debito" and bandeira in BANDEIRAS_DEBITO:
        return f"Cartão de Débito - {bandeira}"
    raise ValueError("Forma de pagamento inválida.")
