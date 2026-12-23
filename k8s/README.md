# Jogo de Adivinhação no Kubernetes

Helm Chart para executar o jogo no [k3d](https://k3d.io), com autoscaling (HPA) no backend.

**Depois de instalar, acesse: http://localhost:30300**

As imagens estão prontas no Docker Hub, e **não é preciso construir nada**:

- [`sgabr13l/guess-backend:1.0.0`](https://hub.docker.com/r/sgabr13l/guess-backend)
- [`sgabr13l/guess-frontend:1.0.0`](https://hub.docker.com/r/sgabr13l/guess-frontend)

## Pré-requisitos

Docker em execução, Git, [k3d](https://k3d.io/stable/#installation), [kubectl](https://kubernetes.io/docs/tasks/tools/) e [Helm](https://helm.sh/docs/intro/install/) 3 ou 4. Para conferir:

```bash
docker ps
k3d version
kubectl version --client
helm version
```

Se faltar o Helm, o instalador oficial é:

```bash
curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash
```

## Instalação

**1. Clone o repositório:**

```bash
git clone https://github.com/sgabr13l/guess_game.git
cd guess_game
```

**2. Crie o cluster** (pule se já tiver um cluster k3d em uso):

```bash
k3d cluster create guess --wait
kubectl wait --for=condition=Ready node --all --timeout=120s
```

**3. Instale o jogo:**

```bash
helm upgrade --install guess-game k8s/guess-game --namespace guess-game --create-namespace --wait --timeout 10m
```

O comando só termina quando tudo está pronto. Na primeira vez leva alguns minutos, porque o cluster baixa as imagens.

**4. Confira os pods.** Todos devem estar `Running` e `1/1`:

```bash
kubectl -n guess-game get pods
```

**5. Abra o acesso ao frontend** e deixe este comando rodando:

```bash
kubectl -n guess-game port-forward svc/guess-game-frontend 30300:80
```

**6. Acesse http://localhost:30300**

Se a porta 30300 estiver ocupada (por exemplo, pela versão em Docker Compose), troque o primeiro número: `8080:80` e http://localhost:8080.

### Como jogar

1. Clique em **Maker**, digite a palavra secreta, crie o jogo e copie o **Game ID**.
2. Em **Breaker**, informe o Game ID e tente adivinhar.

### Alternativa: NodePort, sem port-forward

O frontend também atende na porta 30300 dos nós. Para usá-la direto, crie o cluster já com a porta publicada, no lugar do passo 2, e pule o passo 5:

```bash
k3d cluster create guess --wait -p "30300:30300@server:0"
```

## Componentes instalados

```mermaid
flowchart LR
    N[Navegador] -->|":30300"| FS["Service<br/>guess-game-frontend"]
    FS --> F["Deployment frontend<br/>NGINX + React"]
    F -->|"/api/*"| BS["Service<br/>guess-game-backend"]
    BS --> B["Deployment backend<br/>2 a 6 pods Flask"]
    H[HPA] -.->|escala por CPU| B
    B --> PS["Service<br/>guess-game-postgres"]
    PS --> P["StatefulSet postgres"]
    P --- V[/"PersistentVolumeClaim"/]
```

### Frontend

| Objeto | Função |
|---|---|
| Deployment `guess-game-frontend` | 2 pods com NGINX, que servem o React e repassam `/api` ao backend |
| Service `guess-game-frontend` | Tipo NodePort (30300), entrada do sistema |
| ConfigMap `guess-game-frontend` | Configuração do NGINX para o Kubernetes. Substitui a da imagem, que usa o DNS do Docker Compose |

### Backend

| Objeto | Função |
|---|---|
| Deployment `guess-game-backend` | Pods com a aplicação Flask, executada pelo gunicorn |
| Service `guess-game-backend` | Endereço interno fixo, que distribui as requisições entre os pods prontos |
| HorizontalPodAutoscaler `guess-game-backend` | Mantém de 2 a 6 pods, com meta de 60% da CPU reservada |
| ConfigMap `guess-game-backend` | Script de início, que espera o banco e evita que dois pods criem a tabela ao mesmo tempo |

### Banco de dados

| Objeto | Função |
|---|---|
| StatefulSet `guess-game-postgres` | 1 pod com a imagem oficial do Postgres |
| Service `guess-game-postgres` | Endereço interno do banco, sem acesso de fora do cluster |
| Secret `guess-game-postgres` | Nome do banco, usuário e senha |
| PersistentVolumeClaim `data-guess-game-postgres-0` | Volume de 1 GB com os dados do jogo |

O HPA usa as métricas do **metrics-server**, que já vem instalado no k3d.

### Arquivos

| Caminho | Conteúdo |
|---|---|
| `guess-game/values.yaml` | Versões, réplicas, recursos, limites do HPA e senha |
| `guess-game/templates/` | Manifestos de cada componente |
| `guess-game/files/` | Configuração do NGINX e script de início do backend |

## Demonstração do autoscaling

Logo após a instalação, o HPA pode mostrar `cpu: <unknown>` por até 2 ou 3 minutos, enquanto as primeiras métricas são coletadas. Espere aparecer um percentual:

```bash
kubectl -n guess-game get hpa
```

Gere carga no sistema:

```bash
kubectl -n guess-game run carga --image=busybox:1.37 --restart=Never -- sh -c 'for i in 1 2 3 4 5 6 7 8; do (while true; do wget -q -O /dev/null http://guess-game-frontend/api/health; done) & done; wait'
```

Acompanhe os pods subirem de 2 para 6, em cerca de 1 minuto (Ctrl+C para sair):

```bash
kubectl -n guess-game get hpa -w
```

Remova a carga. O backend volta a 2 pods em cerca de 2 minutos:

```bash
kubectl -n guess-game delete pod carga --now
```

## Resiliência

- **Pods:** se um pod falha ou é apagado, o Kubernetes cria outro, e o Service só envia tráfego aos que estão prontos. Para testar: `kubectl -n guess-game delete pod -l app.kubernetes.io/component=backend`
- **Banco:** a aplicação não refaz sozinha uma conexão perdida. O gunicorn testa a conexão a cada verificação de saúde e reinicia o processo quando ela cai; o script de início espera o banco voltar. O jogo retorna alguns segundos depois do banco.
- **Dados:** ficam no volume, e apagar o pod do Postgres não apaga os jogos.

## Como atualizar

As versões ficam em `k8s/guess-game/values.yaml` (`backend.tag`, `frontend.tag` e `postgres.tag`). Altere o valor para uma tag existente no Docker Hub e repita o comando de instalação:

```bash
helm upgrade --install guess-game k8s/guess-game --namespace guess-game --create-namespace --wait --timeout 10m
```

Só o componente alterado é recriado. Backend e frontend trocam um pod por vez, sem tirar o jogo do ar. O Postgres tem um único pod, então a troca causa alguns segundos de interrupção.

No Postgres, isso vale para versões da mesma linha (17.x). Mudar de linha, como de 17 para 18, exige exportar e importar os dados.

Para ver o histórico e voltar à versão anterior:

```bash
helm -n guess-game history guess-game
helm -n guess-game rollback guess-game
```

## Como remover

Remover o jogo, mantendo os dados:

```bash
helm -n guess-game uninstall guess-game
```

Remover também os dados:

```bash
kubectl delete namespace guess-game
```

Remover o cluster inteiro:

```bash
k3d cluster delete guess
```

## Problemas comuns

- **O passo 3 passou do tempo limite:** em geral é download lento das imagens. Repita o mesmo comando; ele continua de onde parou.
- **Avisos `Couldn't get resource list ... metrics.k8s.io`:** aparecem logo após criar o cluster, enquanto o metrics-server inicia. Não afetam a instalação e somem sozinhos.
- **O port-forward parou:** ele fica preso a um pod do frontend e encerra se esse pod for recriado. Rode o comando de novo.
- **Docker instalado direto no WSL, sem Docker Desktop:** o Windows desliga o WSL quando não há terminal aberto, e o cluster para junto. Mantenha um terminal do WSL aberto.

## Limitações conhecidas

- O código original não foi alterado e escreve a configuração no log ao iniciar, incluindo a senha do banco. A senha padrão é só de demonstração.
- Usuário, senha e nome do banco só valem na criação do volume.
- Um Game ID inexistente retorna erro 500, e não 404, por comportamento do código original. A tela mostra "Game not found" normalmente.
