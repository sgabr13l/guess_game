"""Configuração do gunicorn para o backend do jogo.

A aplicação abre uma única conexão com o Postgres ao iniciar e nunca reconecta.
Se o banco reiniciar, o processo continua vivo (e o /health continua "ok"), mas
toda jogada falha. Para resolver isso sem alterar a aplicação, a conexão é
testada depois de cada /health; se estiver perdida, o worker é encerrado:

- banco disponível: o gunicorn cria outro worker, com uma conexão nova;
- banco fora do ar: o novo worker não inicia, o gunicorn termina e a política
  de restart do Docker tenta de novo até o banco voltar.
"""

bind = "0.0.0.0:5000"

# Um worker síncrono por container: a conexão não é compartilhada entre
# requisições simultâneas. Para escalar, aumente o número de containers.
workers = 1
worker_class = "sync"
timeout = 30

# /tmp do container pode ficar em disco; /dev/shm evita travar o heartbeat.
worker_tmp_dir = "/dev/shm"

accesslog = "-"
access_log_format = '%({x-forwarded-for}i)s "%(r)s" %(s)s'


def post_request(worker, req, environ, resp):
    if req.path != "/health":
        return

    conn = getattr(worker.wsgi.db, "conn", None)
    if conn is None:  # outros tipos de banco não mantêm conexão aberta
        return

    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1")
        conn.rollback()  # não deixa transação aberta
    except Exception as exc:
        worker.log.error("Conexao com o banco perdida, reiniciando worker: %s", exc)
        worker.alive = False
