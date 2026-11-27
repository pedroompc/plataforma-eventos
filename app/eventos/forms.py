from django import forms

from . import choices

FORMAS = [("pix", "Pix"), ("credito", "Cartão de crédito"), ("debito", "Cartão de débito")]
BANDEIRAS = [("", "Selecione a bandeira")] + [(b, b) for b in choices.BANDEIRAS_CREDITO]


class CompraForm(forms.Form):
    nome = forms.CharField(label="Nome completo", max_length=120)
    cpf = forms.CharField(label="CPF", max_length=14,
                          widget=forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "000.000.000-00",
                                                        "data-mascara": "cpf"}))
    email = forms.EmailField(label="E-mail", max_length=120)
    data_nasc = forms.DateField(label="Data de nascimento", widget=forms.DateInput(attrs={"type": "date"}))
    forma = forms.ChoiceField(label="Forma de pagamento", choices=FORMAS, widget=forms.RadioSelect, initial="pix")
    bandeira = forms.ChoiceField(label="Bandeira do cartão", choices=BANDEIRAS, required=False)

    def clean(self):
        dados = super().clean()
        forma, bandeira = dados.get("forma"), dados.get("bandeira") or ""
        if forma in ("credito", "debito"):
            permitidas = choices.BANDEIRAS_CREDITO if forma == "credito" else choices.BANDEIRAS_DEBITO
            if bandeira not in permitidas:
                self.add_error("bandeira", "Escolha uma bandeira aceita para este cartão: " + ", ".join(permitidas) + ".")
                return dados
        if forma:
            dados["tipo_pagamento"] = choices.montar_tipo_pagamento(forma, bandeira)
        return dados


class ConsultaForm(forms.Form):
    cpf = forms.CharField(label="CPF", max_length=14,
                          widget=forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "000.000.000-00",
                                                        "data-mascara": "cpf"}))
    email = forms.EmailField(label="E-mail usado na compra")
