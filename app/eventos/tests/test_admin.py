from django.contrib.auth.models import User
from django.urls import reverse

from eventos.models import Evento, Ingresso

from .test_compra import BaseCompra


class AdminTests(BaseCompra):
    def setUp(self):
        super().setUp()
        self.client.force_login(User.objects.create_superuser("admin", "a@a.com", "x"))

    def test_listagens_abrem(self):
        for nome in ["evento", "ingresso", "local", "organizador", "participante", "comprapagamento"]:
            r = self.client.get(reverse(f"admin:eventos_{nome}_changelist"))
            self.assertEqual(r.status_code, 200, nome)

    def test_relatorios(self):
        compra = self.comprar()
        r = self.client.get(reverse("admin_relatorios"))
        self.assertContains(r, "Show Teste")
        self.assertContains(r, "3 / 3")
        self.client.get(reverse("admin:eventos_comprapagamento_change", args=[compra.codigo]))

    def test_relatorios_exige_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("admin_relatorios")).status_code, 302)

    def test_participantes_por_evento(self):
        self.comprar()
        r = self.client.get(reverse("admin:eventos_participante_changelist"), {"eventos__codigo": self.evento.codigo})
        self.assertContains(r, "Maria Silva")

    def test_evento_termino_antes_do_inicio_mostra_erro(self):
        url = reverse("admin:eventos_evento_change", args=[self.evento.codigo])
        dados = {
            "nome": "X", "descricao": "Y", "categoria": "Cultural", "classificacao_indicativa": "Livre",
            "horario_inicio_0": "2030-01-01", "horario_inicio_1": "10:00",
            "horario_termino_0": "2030-01-01", "horario_termino_1": "09:00",
            "local": self.local.codigo, "organizador": self.evento.organizador_id,
            "ingressos-TOTAL_FORMS": 0, "ingressos-INITIAL_FORMS": 0,
        }
        r = self.client.post(url, dados)
        self.assertContains(r, "O término precisa ser depois do início")

    def test_ingresso_inline_completa_descricao_e_data(self):
        url = reverse("admin:eventos_evento_change", args=[self.evento.codigo])
        inicio = self.evento.horario_inicio
        ingressos = list(self.evento.ingressos.all())
        dados = {
            "nome": self.evento.nome, "descricao": "Y", "categoria": "Cultural", "classificacao_indicativa": "Livre",
            "horario_inicio_0": inicio.strftime("%Y-%m-%d"), "horario_inicio_1": inicio.strftime("%H:%M"),
            "horario_termino_0": inicio.strftime("%Y-%m-%d"), "horario_termino_1": "23:59",
            "local": self.local.codigo, "organizador": self.evento.organizador_id,
            "ingressos-TOTAL_FORMS": 3, "ingressos-INITIAL_FORMS": 2,
            "ingressos-2-evento_descricao": "VIP", "ingressos-2-preco": "99.00", "ingressos-2-data_evento": "",
        }
        for n, i in enumerate(ingressos):
            dados.update({f"ingressos-{n}-codigo": i.codigo, f"ingressos-{n}-evento": self.evento.codigo,
                          f"ingressos-{n}-evento_descricao": i.evento_descricao, f"ingressos-{n}-preco": i.preco,
                          f"ingressos-{n}-data_evento": i.data_evento.isoformat()})
        r = self.client.post(url, dados)
        self.assertEqual(r.status_code, 302, r.content[:3000])
        vip = Ingresso.objects.get(preco="99.00")
        self.assertEqual(vip.evento_descricao, "Show Teste - VIP")
        self.assertEqual(vip.data_evento, inicio.date())
