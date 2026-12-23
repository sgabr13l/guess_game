"""Inicia o backend quando o banco estiver pronto.

Se o gunicorn subisse sem banco, o container terminaria com erro várias vezes e
o Kubernetes aumentaria a espera entre reinícios (até 5 minutos). Aqui o
container aguarda, e o jogo volta logo depois do banco.
"""
import os
import signal
import sys
import time

import psycopg2

signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

while True:
    try:
        lock = psycopg2.connect(
            host=os.environ["FLASK_DB_HOST"],
            dbname=os.environ["FLASK_DB_NAME"],
            user=os.environ["FLASK_DB_USER"],
            password=os.environ["FLASK_DB_PASSWORD"],
        )
        # Um pod por vez: carregar a aplicação cria a tabela, e criações
        # simultâneas em um banco vazio dariam erro.
        lock.cursor().execute("SELECT pg_advisory_lock(1)")
        import run  # noqa: F401
        break
    except psycopg2.OperationalError as exc:
        print(f"Aguardando o banco: {exc}", flush=True)
        time.sleep(2)

# Substitui este processo; as conexões abertas acima são encerradas.
os.execvp("gunicorn", ["gunicorn", "--config", "/etc/gunicorn.conf.py", "run:app"])
