"""
Executor de testes que monta o banco de TESTE com o schema da equipe.

Como os modelos são managed=False, o Django não cria as tabelas no banco de
teste. Aqui executamos:
  - a parte de criação de tabelas do banco-de-dados-eventos.sql (sem os dados)
  - o 02-ajustes.sql (coluna quantidade + triggers)
"""
from pathlib import Path

from django.conf import settings
from django.db import connections
from django.test.runner import DiscoverRunner


def dividir_sql(texto: str) -> list[str]:
    """Divide um script em comandos, respeitando a diretiva DELIMITER."""
    comandos, atual, delimitador = [], [], ";"
    for linha in texto.splitlines():
        limpa = linha.strip()
        if limpa.upper().startswith("DELIMITER "):
            delimitador = limpa.split()[1]
            continue
        if limpa.startswith("--") and not atual:
            continue
        atual.append(linha)
        if limpa.endswith(delimitador):
            comando = "\n".join(atual).rstrip()[: -len(delimitador)].strip()
            if comando:
                comandos.append(comando)
            atual = []
    return comandos


def schema_da_equipe() -> list[str]:
    pasta = Path(settings.SQL_SCRIPTS_DIR)
    original = (pasta / "01-banco.sql").read_text(encoding="utf-8")
    # Só as tabelas: do primeiro CREATE TABLE até o início da inserção de dados
    inicio = original.index("CREATE TABLE")
    fim = original.index("ETAPA 3")
    ddl = original[inicio:fim].rsplit("\n", 1)[0]
    ajustes = (pasta / "02-ajustes.sql").read_text(encoding="utf-8")
    comandos = dividir_sql(ddl) + dividir_sql(ajustes)
    return [c for c in comandos if not c.upper().startswith(("USE ", "SET NAMES"))]


class RunnerComSchemaDaEquipe(DiscoverRunner):
    def setup_databases(self, **kwargs):
        configuracao = super().setup_databases(**kwargs)
        conexao = connections["default"]
        # Segurança: só executa se o Django realmente criou o banco de TESTE
        # (quando nenhum teste usa banco, ele continua apontando para o real).
        if not conexao.settings_dict["NAME"].startswith("test_"):
            return configuracao
        with conexao.cursor() as cursor:
            for comando in schema_da_equipe():
                cursor.execute(comando)
        return configuracao
