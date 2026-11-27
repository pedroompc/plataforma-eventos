from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db import IntegrityError, OperationalError, connection, transaction
from django.test import TestCase

from eventos.models import CompraPagamento, Evento, Ingresso, Local, Organizador, Participa, Participante, Tem
from eventos.services.compra import (
    CompraError,
    cancelar_compra,
    confirmar_pagamento,
    normalizar_cpf,
    realizar_compra,
    vagas_restantes,
)

DADOS = dict(nome="Maria Silva", cpf="123.456.789-00", email="maria@exemplo.com",
             data_nasc=date(1995, 5, 10), tipo_pagamento="PIX")


class BaseCompra(TestCase):
    def setUp(self):
        org = Organizador.objects.create(cnpj="12.345.678/0001-90", nome="Org Teste")
        self.local = Local.objects.create(bairro="Boa Viagem", logradouro="Rua A, 1", cep="51000-000",
                                          capacidade_maxima=3)
        inicio = datetime.now().replace(microsecond=0) + timedelta(days=30)
        self.evento = Evento.objects.create(
            nome="Show Teste", descricao="Desc", horario_inicio=inicio, horario_termino=inicio + timedelta(hours=2),
            categoria="Cultural", classificacao_indicativa="18 anos", local=self.local, organizador=org)
        self.inteira = Ingresso.objects.create(preco=Decimal("50.00"), evento_descricao="Show Teste - Inteira",
                                               data_evento=inicio.date(), evento=self.evento)
        self.meia = Ingresso.objects.create(preco=Decimal("25.00"), evento_descricao="Show Teste - Meia-entrada",
                                            data_evento=inicio.date(), evento=self.evento)

    def comprar(self, itens=None, **extra):
        dados = {**DADOS, **extra}
        return realizar_compra(self.evento.codigo, itens or {self.inteira.codigo: 2, self.meia.codigo: 1}, **dados)


class RealizarCompraTests(BaseCompra):
    def test_compra_valida_grava_tudo(self):
        compra = self.comprar()
        self.assertEqual(compra.status_compra, "Pendente")
        self.assertEqual(compra.valor_total, Decimal("125.00"))
        self.assertEqual(Tem.objects.filter(compra=compra).count(), 2)
        self.assertEqual(Tem.objects.get(compra=compra, ingresso=self.inteira).quantidade, 2)
        self.assertTrue(Participa.objects.filter(participante_id="123.456.789-00", evento=self.evento).exists())
        self.assertTrue(compra.cod_pg)
        self.assertEqual(vagas_restantes(self.evento), 0)

    def test_capacidade_excedida_bloqueia(self):
        with self.assertRaisesMessage(CompraError, "vaga"):
            self.comprar({self.inteira.codigo: 4})
        self.assertEqual(CompraPagamento.objects.count(), 0)
        self.assertEqual(Participante.objects.count(), 0)

    def test_idade_abaixo_bloqueia(self):
        with self.assertRaisesMessage(CompraError, "classificação"):
            self.comprar(data_nasc=date.today() - timedelta(days=365 * 15))
        self.assertEqual(CompraPagamento.objects.count(), 0)

    def test_reutiliza_participante(self):
        self.comprar({self.inteira.codigo: 1})
        self.comprar({self.inteira.codigo: 1}, nome="Outro Nome Ignorado")
        self.assertEqual(Participante.objects.count(), 1)
        self.assertEqual(Participante.objects.get().nome, "Maria Silva")
        self.assertEqual(CompraPagamento.objects.count(), 2)

    def test_cpf_com_outro_email_bloqueia(self):
        self.comprar({self.inteira.codigo: 1})
        with self.assertRaisesMessage(CompraError, "e-mail"):
            self.comprar({self.inteira.codigo: 1}, email="outro@exemplo.com")

    def test_email_de_outro_cpf_bloqueia(self):
        self.comprar({self.inteira.codigo: 1})
        with self.assertRaisesMessage(CompraError, "e-mail"):
            self.comprar({self.inteira.codigo: 1}, cpf="987.654.321-00")

    def test_sem_itens_bloqueia(self):
        with self.assertRaisesMessage(CompraError, "Selecione ao menos um ingresso"):
            self.comprar({self.inteira.codigo: 0})

    def test_ingresso_de_outro_evento_bloqueia(self):
        with self.assertRaises(CompraError):
            self.comprar({999999: 1})

    def test_evento_passado_bloqueia(self):
        self.evento.horario_inicio = datetime.now() - timedelta(days=2)
        self.evento.horario_termino = datetime.now() - timedelta(days=1)
        self.evento.save()
        with self.assertRaisesMessage(CompraError, "encerrad"):
            self.comprar({self.inteira.codigo: 1})

    def test_cpf_sem_mascara_normaliza(self):
        self.assertEqual(normalizar_cpf("12345678900"), "123.456.789-00")
        compra = self.comprar({self.inteira.codigo: 1}, cpf="12345678900")
        self.assertEqual(compra.participante_id, "123.456.789-00")

    def test_cpf_invalido_bloqueia(self):
        with self.assertRaisesMessage(CompraError, "CPF"):
            self.comprar({self.inteira.codigo: 1}, cpf="123")

    def test_cancelada_libera_vaga(self):
        compra = self.comprar()
        cancelar_compra(compra.cod_pg)
        self.assertEqual(vagas_restantes(self.evento), 3)


class PagamentoTests(BaseCompra):
    def test_confirmar_pagamento_muda_para_pago(self):
        compra = self.comprar({self.inteira.codigo: 1})
        self.assertEqual(confirmar_pagamento(compra.cod_pg).status_compra, "Pago")

    def test_confirmar_compra_cancelada_bloqueia(self):
        compra = self.comprar({self.inteira.codigo: 1})
        cancelar_compra(compra.cod_pg)
        with self.assertRaises(CompraError):
            confirmar_pagamento(compra.cod_pg)


class TriggerTests(BaseCompra):
    """Garante que o banco bloqueia sozinho, mesmo sem passar pelo Django."""

    def _compra_crua(self, nasc):
        p = Participante.objects.create(cpf="111.222.333-44", nome="X", data_nasc=nasc, email="x@x.com")
        return CompraPagamento.objects.create(valor_total=0, data_hora_compra=datetime.now(),
                                              status_compra="Pendente", participante=p,
                                              tipo_pagamento="PIX", cod_pg="TESTE1")

    def _insert_tem(self, compra, qtd):
        with transaction.atomic(), connection.cursor() as c:
            c.execute("INSERT INTO Tem (fk_Ingresso_codigo, fk_Compra_Pagamento_codigo, quantidade) "
                      "VALUES (%s, %s, %s)", [self.inteira.codigo, compra.codigo, qtd])

    def test_trigger_capacidade_no_banco(self):
        compra = self._compra_crua(date(1990, 1, 1))
        with self.assertRaises((OperationalError, IntegrityError)) as ctx:
            self._insert_tem(compra, 4)
        self.assertIn("Capacidade", str(ctx.exception))

    def test_trigger_classificacao_no_banco(self):
        compra = self._compra_crua(date.today() - timedelta(days=365 * 10))
        with self.assertRaises((OperationalError, IntegrityError)) as ctx:
            self._insert_tem(compra, 1)
        self.assertIn("classifica", str(ctx.exception))
