# Imagem do backend (Flask). Contexto de build: raiz do repositório.
ARG PYTHON_VERSION=3.12
FROM python:${PYTHON_VERSION}-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependências antes do código, para aproveitar o cache de camadas.
# O gunicorn fica aqui, e não no requirements.txt, para não alterar a aplicação.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn==23.0.0

COPY run.py .
COPY guess/ guess/
COPY repository/ repository/
COPY docker/gunicorn.conf.py /etc/gunicorn.conf.py

RUN useradd --system --no-create-home app
USER app

EXPOSE 5000

# A requisição ao /health também dispara a verificação da conexão com o banco
# (ver docker/gunicorn.conf.py).
HEALTHCHECK --interval=5s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=2)"]

CMD ["gunicorn", "--config", "/etc/gunicorn.conf.py", "run:app"]
