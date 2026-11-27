"""
Relatórios do proprietário: vendas e arrecadação por evento.

As consultas estão em SQL puro de propósito, para mostrar na apresentação
como os JOINs entre as tabelas do modelo produzem os números.
"""
from django.contrib import admin
from django.core.paginator import Paginator
from django.db import connection
from django.shortcuts import render

TOTAIS_SQL = """
SELECT
  (SELECT COALESCE(SUM(valor_total), 0) FROM Compra_Pagamento WHERE status_compra = 'Pago')      AS arrecadado,
  (SELECT COALESCE(SUM(t.quantidade), 0)
     FROM Tem t JOIN Compra_Pagamento c ON c.codigo = t.fk_Compra_Pagamento_codigo
    WHERE c.status_compra = 'Pago')                                                                AS ingressos_pagos,
  (SELECT COUNT(*) FROM Participante)                                                              AS participantes,
  (SELECT COUNT(*) FROM Evento WHERE horario_inicio >= NOW())                                      AS eventos_futuros
"""

STATUS_SQL = """
SELECT status_compra, COUNT(*) AS compras, COALESCE(SUM(valor_total), 0) AS valor
  FROM Compra_Pagamento
 GROUP BY status_compra
 ORDER BY compras DESC
"""

# Vendas por evento: ingressos vendidos x capacidade do local e arrecadação
POR_EVENTO_SQL = """
SELECT e.codigo, e.nome, e.horario_inicio, e.categoria, l.bairro, l.capacidade_maxima,
       COALESCE(SUM(CASE WHEN c.status_compra IN ('Pago','Pendente') THEN t.quantidade END), 0) AS ocupadas,
       COALESCE(SUM(CASE WHEN c.status_compra = 'Pago' THEN t.quantidade END), 0)              AS pagos,
       COALESCE(SUM(CASE WHEN c.status_compra = 'Pago' THEN t.quantidade * i.preco END), 0)    AS arrecadado,
       (SELECT COUNT(*) FROM Participa p WHERE p.fk_Evento_codigo = e.codigo)                   AS participantes
  FROM Evento e
  JOIN `Local` l               ON l.codigo = e.fk_Local_codigo
  LEFT JOIN Ingresso i         ON i.fk_Evento_codigo = e.codigo
  LEFT JOIN Tem t              ON t.fk_Ingresso_codigo = i.codigo
  LEFT JOIN Compra_Pagamento c ON c.codigo = t.fk_Compra_Pagamento_codigo
 WHERE e.nome LIKE %s
 GROUP BY e.codigo, e.nome, e.horario_inicio, e.categoria, l.bairro, l.capacidade_maxima
 ORDER BY {ordem}
"""

ORDENS = {
    "arrecadado": "arrecadado DESC",
    "data": "e.horario_inicio",
    "ocupacao": "ocupadas / l.capacidade_maxima DESC",
}


def _dicts(cursor):
    colunas = [c[0] for c in cursor.description]
    return [dict(zip(colunas, linha)) for linha in cursor.fetchall()]


@admin.site.admin_view
def relatorios(request):
    ordem = request.GET.get("ordem", "arrecadado")
    busca = request.GET.get("q", "")
    with connection.cursor() as cursor:
        cursor.execute(TOTAIS_SQL)
        totais = _dicts(cursor)[0]
        cursor.execute(STATUS_SQL)
        por_status = _dicts(cursor)
        cursor.execute(POR_EVENTO_SQL.format(ordem=ORDENS.get(ordem, ORDENS["arrecadado"])), [f"%{busca}%"])
        eventos = _dicts(cursor)
    for e in eventos:
        e["percentual"] = round(100 * e["ocupadas"] / e["capacidade_maxima"]) if e["capacidade_maxima"] else 0
    pagina = Paginator(eventos, 25).get_page(request.GET.get("pagina"))
    contexto = {
        **admin.site.each_context(request),
        "title": "Relatórios de vendas",
        "totais": totais, "por_status": por_status, "pagina": pagina, "ordem": ordem, "q": busca,
    }
    return render(request, "admin/relatorios.html", contexto)
