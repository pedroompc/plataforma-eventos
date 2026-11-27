"""
Modelos que mapeiam as tabelas criadas pela equipe em banco-de-dados-eventos.sql.

managed = False  ->  o Django NUNCA cria, altera ou apaga essas tabelas;
ele apenas lê e grava dados nelas.
"""
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models

from . import choices

# Mesmos formatos exigidos pelos CHECKs do banco
valida_cnpj = RegexValidator(r"^\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}$", "Use o formato 00.000.000/0000-00.")
valida_cpf = RegexValidator(r"^\d{3}\.\d{3}\.\d{3}-\d{2}$", "Use o formato 000.000.000-00.")
valida_cep = RegexValidator(r"^\d{5}-\d{3}$", "Use o formato 00000-000.")


class Organizador(models.Model):
    cnpj = models.CharField("CNPJ", primary_key=True, max_length=18, db_column="CNPJ", validators=[valida_cnpj])
    nome = models.CharField(max_length=120)

    class Meta:
        managed = False
        db_table = "Organizador"
        verbose_name_plural = "organizadores"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Local(models.Model):
    codigo = models.AutoField("código", primary_key=True)
    bairro = models.CharField(max_length=80)
    logradouro = models.CharField(max_length=150)
    cep = models.CharField("CEP", max_length=9, db_column="CEP", validators=[valida_cep])
    capacidade_maxima = models.IntegerField("capacidade máxima", validators=[MinValueValidator(1)])

    class Meta:
        managed = False
        db_table = "Local"
        verbose_name_plural = "locais"
        ordering = ["bairro", "logradouro"]

    def __str__(self):
        return f"{self.logradouro} — {self.bairro}"


class Participante(models.Model):
    cpf = models.CharField("CPF", primary_key=True, max_length=14, db_column="CPF", validators=[valida_cpf])
    nome = models.CharField(max_length=120)
    data_nasc = models.DateField("data de nascimento")
    email = models.EmailField("e-mail", max_length=120, unique=True)

    class Meta:
        managed = False
        db_table = "Participante"
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} ({self.cpf})"


class Evento(models.Model):
    codigo = models.AutoField("código", primary_key=True)
    nome = models.CharField(max_length=150)
    descricao = models.CharField("descrição", max_length=500)
    horario_inicio = models.DateTimeField("início")
    horario_termino = models.DateTimeField("término")
    categoria = models.CharField(max_length=30, choices=choices.CATEGORIAS)
    classificacao_indicativa = models.CharField("classificação indicativa", max_length=10,
                                                choices=choices.CLASSIFICACOES)
    local = models.ForeignKey(Local, on_delete=models.PROTECT, db_column="fk_Local_codigo",
                              related_name="eventos")
    organizador = models.ForeignKey(Organizador, on_delete=models.PROTECT, db_column="fk_Organizador_CNPJ",
                                    related_name="eventos")
    participantes = models.ManyToManyField(Participante, through="Participa", related_name="eventos")

    class Meta:
        managed = False
        db_table = "Evento"
        ordering = ["horario_inicio"]

    def __str__(self):
        return self.nome

    def clean(self):
        if self.horario_inicio and self.horario_termino and self.horario_termino <= self.horario_inicio:
            raise ValidationError({"horario_termino": "O término precisa ser depois do início."})


class Ingresso(models.Model):
    """Um TIPO de ingresso do evento (ex.: Inteira, Meia-entrada, VIP)."""
    codigo = models.AutoField("código", primary_key=True)
    preco = models.DecimalField("preço", max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    evento_descricao = models.CharField("descrição", max_length=200, db_column="evento")
    data_evento = models.DateField("data do evento")
    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, db_column="fk_Evento_codigo",
                               related_name="ingressos")

    class Meta:
        managed = False
        db_table = "Ingresso"
        ordering = ["preco"]

    def __str__(self):
        return self.evento_descricao

    @property
    def tipo(self):
        """'Noite de Frevo - Inteira' -> 'Inteira'."""
        return self.evento_descricao.rsplit(" - ", 1)[-1]


class CompraPagamento(models.Model):
    codigo = models.AutoField("código", primary_key=True)
    valor_total = models.DecimalField("valor total", max_digits=10, decimal_places=2)
    data_hora_compra = models.DateTimeField("data/hora da compra")
    status_compra = models.CharField("status", max_length=20, choices=choices.STATUS)
    participante = models.ForeignKey(Participante, on_delete=models.PROTECT, db_column="fk_Participante_CPF",
                                     related_name="compras")
    tipo_pagamento = models.CharField("forma de pagamento", max_length=40, choices=choices.TIPOS_PAGAMENTO)
    cod_pg = models.CharField("código do pagamento", max_length=30, unique=True)

    class Meta:
        managed = False
        db_table = "Compra_Pagamento"
        verbose_name = "compra"
        ordering = ["-data_hora_compra"]

    def __str__(self):
        return f"Compra #{self.codigo}"


class Tem(models.Model):
    """Itens da compra: qual ingresso e quantas unidades."""
    pk = models.CompositePrimaryKey("ingresso", "compra")
    ingresso = models.ForeignKey(Ingresso, on_delete=models.PROTECT, db_column="fk_Ingresso_codigo",
                                 related_name="itens")
    compra = models.ForeignKey(CompraPagamento, on_delete=models.PROTECT, db_column="fk_Compra_Pagamento_codigo",
                               related_name="itens")
    quantidade = models.IntegerField(default=1)

    class Meta:
        managed = False
        db_table = "Tem"
        verbose_name = "item da compra"
        verbose_name_plural = "itens da compra"

    @property
    def subtotal(self):
        return self.ingresso.preco * self.quantidade


class Participa(models.Model):
    pk = models.CompositePrimaryKey("participante", "evento")
    participante = models.ForeignKey(Participante, on_delete=models.PROTECT, db_column="fk_Participante_CPF")
    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, db_column="fk_Evento_codigo")

    class Meta:
        managed = False
        db_table = "Participa"
