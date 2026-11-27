# Plataforma de Eventos — Projeto Integrador

Plataforma de eventos online que conecta organizadores e participantes: cadastro de eventos, busca, venda de ingressos, pagamento (simulado) e relatórios de vendas.

**Tecnologias:** MySQL 8.4 · Python 3.12 · Django 5.2 · Docker Compose

## Como rodar

Pré-requisito: [Docker Desktop](https://www.docker.com/products/docker-desktop/) aberto.

```bash
cp .env.example .env      # só na primeira vez (ajuste as senhas se quiser)
docker compose up --build
```

Na primeira subida, o MySQL executa automaticamente:
1. `banco-de-dados-eventos.sql`, o banco da equipe (tabelas + dados de exemplo), **sem nenhuma alteração**;
2. `banco/02-ajustes.sql`, os ajustes para ficar igual ao Diagrama ER e às regras de negócio (veja abaixo);
3. `banco/03-permissoes.sh`, que permite ao Django criar o banco de testes.

| O quê | Endereço | Acesso |
|---|---|---|
| Site público | http://localhost:8000 | — |
| Área do proprietário | http://localhost:8000/admin | usuário e senha em `DJANGO_SUPERUSER_*` no `.env` (padrão `admin` / `admin123`) |
| Relatórios | http://localhost:8000/admin/relatorios/ | mesmo login |
| Adminer (ver o banco) | http://localhost:8080 | servidor `db`, usuário e senha `MYSQL_USER` / `MYSQL_PASSWORD` do `.env`, base `gestao_eventos` |
| MySQL direto (DBeaver, Workbench) | `localhost:3310` | mesmas credenciais |

**Recomeçar o banco do zero** (apaga as compras feitas e recarrega os scripts):
```bash
docker compose down -v && docker compose up --build
```

**Rodar os testes automatizados:**
```bash
docker compose exec web python manage.py test eventos
```

## O que o sistema faz

**Visitante (sem login)**
- Busca eventos por nome, categoria, data e local/bairro.
- Escolhe tipos de ingresso e quantidades; o total é calculado pelo sistema.
- Informa nome, CPF, e-mail e data de nascimento e paga por Pix, cartão de crédito ou débito (simulado: guarda só a bandeira).
- Consulta o histórico em **Meus ingressos** com CPF + e-mail.

**Proprietário (/admin)**
- Cadastra organizadores, locais, eventos (com os tipos de ingresso na mesma tela), ingressos e participantes.
- Gerencia compras: marcar como Pago, Cancelado ou Reembolsado.
- **Relatórios:** arrecadação, compras por status e, por evento, ocupação × capacidade, arrecadação e participantes.

## Regras de negócio e onde estão

| Regra (da apresentação) | Banco de dados | Django |
|---|---|---|
| Compra e pagamento gravados juntos | — | `transaction.atomic()` em `services/compra.py` |
| Não vender além da capacidade do local | trigger `trg_tem_capacidade` | verificação + `SELECT ... FOR UPDATE` no evento (concorrência) |
| Idade ≥ classificação indicativa | trigger `trg_tem_classificacao` | verificação com mensagem amigável |
| Término depois do início; preço ≥ 0; capacidade > 0 | CHECK | validadores nos modelos |
| CPF, CNPJ e e-mail únicos | PK / UNIQUE | validação no formulário |
| Do cartão, guardar só a bandeira | `tipo_pagamento` | o formulário não pede o número |

### Por que existe o `02-ajustes.sql`
No Diagrama ER, um **Ingresso** é um *tipo* de ingresso (Inteira, Meia, VIP) que pode aparecer em **várias compras** (0,n). O `.sql` original tinha a restrição `uq_tem_ingresso`, que permitia vender cada ingresso **uma única vez**: todos os 1.200 ingressos de exemplo já estavam vendidos. O ajuste:
1. remove `uq_tem_ingresso`;
2. acrescenta `Tem.quantidade` (ex.: 2 Inteiras na mesma compra);
3. cria os dois triggers prometidos nas regras de negócio.

Compras **Pendentes** reservam vaga até serem pagas ou canceladas.

## Estrutura

```
banco-de-dados-eventos.sql   banco original da equipe (intocado)
banco/                       ajustes e permissões executados após o original
docker-compose.yml           MySQL + Django + Adminer
app/
  config/                    configurações do Django
  eventos/
    models.py                mapeamento das tabelas (managed = False)
    services/compra.py       regras da compra (transação, capacidade, idade)
    views.py, forms.py       site público
    admin.py, relatorios.py  área do proprietário (relatórios em SQL puro)
    templates/, static/      páginas, CSS e JS
    tests/                   testes automatizados
```
