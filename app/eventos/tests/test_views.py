from datetime import date

from django.urls import reverse

from eventos.models import CompraPagamento

from .test_compra import BaseCompra


class SitePublicoTests(BaseCompra):
    def test_home(self):
        r = self.client.get(reverse("eventos:home"))
        self.assertContains(r, "Show Teste")

    def test_lista_filtra_por_categoria(self):
        r = self.client.get(reverse("eventos:lista"), {"categoria": "Cultural"})
        self.assertContains(r, "Show Teste")
        r = self.client.get(reverse("eventos:lista"), {"categoria": "Tecnologia"})
        self.assertNotContains(r, "Show Teste")

    def test_lista_data_invalida_nao_quebra(self):
        r = self.client.get(reverse("eventos:lista"), {"de": "abc"})
        self.assertEqual(r.status_code, 200)

    def test_detalhe_404(self):
        self.assertEqual(self.client.get(reverse("eventos:detalhe", args=[999999])).status_code, 404)

    def test_pagamento_404(self):
        self.assertEqual(self.client.get(reverse("eventos:pagamento", args=["NAOEXISTE"])).status_code, 404)

    def test_comprar_sem_itens_volta_ao_evento(self):
        r = self.client.get(reverse("eventos:comprar", args=[self.evento.codigo]))
        self.assertRedirects(r, reverse("eventos:detalhe", args=[self.evento.codigo]))

    def test_fluxo_completo(self):
        url = reverse("eventos:comprar", args=[self.evento.codigo])
        r = self.client.post(url, {
            f"qtd_{self.inteira.codigo}": 2, "nome": "Ana", "cpf": "11122233344", "email": "ana@ex.com",
            "data_nasc": "1990-01-01", "forma": "credito", "bandeira": "Visa",
        })
        compra = CompraPagamento.objects.get()
        self.assertRedirects(r, reverse("eventos:pagamento", args=[compra.cod_pg]))
        self.assertEqual(compra.tipo_pagamento, "Cartão de Crédito - Visa")
        self.client.post(reverse("eventos:pagamento", args=[compra.cod_pg]), {"acao": "confirmar"})
        compra.refresh_from_db()
        self.assertEqual(compra.status_compra, "Pago")
        r = self.client.post(reverse("eventos:meus_ingressos"), {"cpf": "111.222.333-44", "email": "ana@ex.com"})
        self.assertContains(r, "Show Teste - Inteira")

    def test_debito_com_bandeira_nao_aceita(self):
        url = reverse("eventos:comprar", args=[self.evento.codigo])
        r = self.client.post(url, {
            f"qtd_{self.inteira.codigo}": 1, "nome": "Ana", "cpf": "11122233344", "email": "ana@ex.com",
            "data_nasc": "1990-01-01", "forma": "debito", "bandeira": "Hipercard",
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(CompraPagamento.objects.exists())

    def test_erro_de_regra_aparece_no_formulario(self):
        url = reverse("eventos:comprar", args=[self.evento.codigo])
        r = self.client.post(url, {
            f"qtd_{self.inteira.codigo}": 1, "nome": "Ana", "cpf": "11122233344", "email": "ana@ex.com",
            "data_nasc": date.today().replace(year=date.today().year - 12).isoformat(), "forma": "pix",
        })
        self.assertContains(r, "classificação indicativa")
