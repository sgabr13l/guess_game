# Jogo de Adivinhação com Docker Compose

Estrutura em Docker Compose para o [guess_game](https://github.com/fams/guess_game): backend Flask, banco Postgres e NGINX como proxy reverso, balanceador de carga e servidor do frontend React.

**Depois de subir, acesse: http://localhost:30300**

> **Versão em Kubernetes (k3d, Helm e HPA):** instruções em [k8s/README.md](k8s/README.md).

O código da aplicação não foi alterado. O README do projeto original está em [README-original.md](README-original.md).

## Como rodar

Requisitos: Git e Docker com o plugin Compose v2 (`docker compose version`). Não é preciso instalar Python, Node ou Postgres.

```bash
git clone https://github.com/sgabr13l/guess_game.git
cd guess_game
docker compose up -d
```

A primeira execução constrói as imagens e leva alguns minutos. Para conferir:

```bash
docker compose ps -a
```

O esperado é `db`, `frontend` e os três `backend` como `healthy`, e `db-init` como `Exited (0)`: ele só cria a tabela e termina.

### Como jogar

1. Abra http://localhost:30300 e clique em **Maker**.
2. Digite a palavra secreta, crie o jogo e copie o **Game ID**.
3. Em **Breaker**, informe o Game ID e tente adivinhar.

### Outros comandos

| Objetivo | Comando |
|---|---|
| Ver os logs | `docker compose logs -f` |
| Parar, mantendo os dados | `docker compose down` |
| Parar e **apagar os dados** | `docker compose down -v` |

### Configuração opcional

Tudo funciona com os valores padrão. Para mudar porta, versões, senha ou número de réplicas, copie o arquivo de exemplo e edite o `.env`:

```bash
cp .env.example .env
```

## Arquitetura

```mermaid
flowchart LR
    N[Navegador] -->|":30300"| F["frontend<br/>NGINX + React"]
    F -->|"/api/*"| B1[backend 1]
    F -->|"/api/*"| B2[backend 2]
    F -->|"/api/*"| B3[backend 3]
    B1 --> D[("db<br/>Postgres")]
    B2 --> D
    B3 --> D
    D --- V[/"volume db-data"/]
```

| Arquivo | Conteúdo |
|---|---|
| `docker-compose.yml` | Serviços, redes e volume |
| `Dockerfile` | Imagem do backend |
| `docker/gunicorn.conf.py` | Servidor do backend e recuperação da conexão com o banco |
| `frontend/Dockerfile` | Build do React e imagem do NGINX |
| `frontend/nginx/default.conf` | Proxy reverso e balanceamento |
| `.env.example` | Versões e configurações |

## Decisões de design

### Serviços

- **`frontend`**: o React é compilado em Node 18, e a imagem final leva só o NGINX e os arquivos prontos. É o único serviço com porta exposta.
- **`backend`**: Python 3.12 com gunicorn, no lugar do servidor de desenvolvimento do Flask. São 3 réplicas com um worker cada, porque a aplicação usa uma única conexão com o banco por processo.
- **`db`**: imagem oficial do Postgres.
- **`db-init`**: carrega a aplicação uma vez para criar a tabela. Sem ele, as réplicas disputariam essa criação ao subir juntas com o banco vazio.

O endereço do backend é gravado no JavaScript durante o build. Foi usado o caminho relativo `/api`, então o navegador fala sempre com a mesma origem da página, em qualquer host ou porta.

### Redes

- **`web-net`**: NGINX e backends.
- **`db-net`**: backends e Postgres. É interna, sem acesso externo, e o NGINX não participa dela.

### Volume

Os dados ficam no volume nomeado `db-data`, separado do container. Recriar ou atualizar o Postgres não apaga os jogos.

### Balanceamento de carga

O NGINX distribui as requisições em **round-robin**. Como o estado do jogo fica no Postgres, qualquer réplica atende qualquer jogada, sem sessão fixa.

- O nome `backend` resolve para o IP de todas as réplicas, e o NGINX refaz essa consulta a cada 5 s. Assim ele acompanha réplicas criadas ou removidas sem reiniciar.
- Se uma réplica não aceita a conexão, a requisição segue para a próxima.
- Um `POST` já enviado não é repetido, para não criar o mesmo jogo duas vezes.

O cabeçalho `X-Backend-Server` mostra quem respondeu:

```bash
for i in 1 2 3 4 5 6; do curl -si http://localhost:30300/api/health | grep -i x-backend-server; done
```

### Resiliência

- `restart: unless-stopped` reinicia qualquer container cujo processo termine.
- Os healthchecks controlam a ordem de subida: banco, `db-init`, backends e NGINX.
- **Queda do banco:** a aplicação não refaz a conexão perdida, e o processo continuaria vivo, mas falhando. O gunicorn testa essa conexão a cada verificação de saúde (5 s) e troca o worker quando ela cai. O jogo volta sozinho poucos segundos depois do banco.

Para simular uma falha, encerre o processo principal de um backend:

```bash
docker compose exec backend python -c "import os; os.kill(1, 15)"
docker compose ps
```

O container reaparece com o tempo de execução zerado. Já `docker kill` e `docker stop` contam como parada manual, e nesses casos o Docker não reinicia o container.

## Como atualizar os componentes

As versões ficam no `.env` (criado a partir do `.env.example`). Atualizar é trocar o valor e recriar só aquele serviço.

### Backend

Altere `BACKEND_VERSION`, por exemplo para `1.1.0`, e rode:

```bash
docker compose build backend
docker compose up -d backend
```

### Frontend

Altere `FRONTEND_VERSION` e rode:

```bash
docker compose build frontend
docker compose up -d frontend
```

O build e o `up` são separados de propósito: `up --build frontend` também recriaria os backends.

### Banco de dados

Altere `POSTGRES_VERSION`, por exemplo de `17.11-alpine` para `17.12-alpine`, e rode:

```bash
docker compose up -d
```

Isso vale para versões da mesma linha (17.x). Mudar de linha, como de 17 para 18, é uma limitação do próprio Postgres: o formato dos dados muda e é preciso exportar e importar o banco. Para gerar uma cópia antes de qualquer atualização:

```bash
docker compose exec -T db pg_dump -U guess guess > backup.sql
```

### Imagens base

`PYTHON_VERSION`, `NODE_VERSION` e `NGINX_VERSION` definem as bases usadas no build. O NGINX precisa ser 1.27.3 ou mais novo, por causa da resolução dinâmica de DNS no `upstream`.

### Voltar uma versão

Restaure o valor anterior no `.env` e rode `docker compose up -d backend` (ou `frontend`). A imagem antiga continua na máquina, então não há novo build.

### Mudar o número de réplicas

Altere `BACKEND_REPLICAS` e rode `docker compose up -d`.

## Limitações conhecidas

- O Compose troca todas as réplicas de uma vez, então atualizar o backend deixa o jogo fora do ar por alguns segundos.
- Com Postgres, um Game ID inexistente retorna erro 500, e não 404. É um comportamento do código original; a tela mostra "Game not found" normalmente.
- O código original escreve a configuração no log ao iniciar, incluindo a senha do banco. A senha padrão é só de demonstração: não use uma senha real.
- Usuário, senha e nome do banco só valem na criação do volume. Mudá-los depois exige recriar o volume, o que apaga os dados.

## Problemas comuns

- **Porta 30300 em uso:** defina outra em `HTTP_PORT`, no `.env`.
- **Docker instalado direto no WSL, sem Docker Desktop:** o Windows desliga o WSL quando não há terminal aberto, e os containers param junto. Mantenha um terminal do WSL aberto.
