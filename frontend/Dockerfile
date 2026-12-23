# Imagem do frontend: compila o React e serve os arquivos com o NGINX, que
# também é o proxy reverso do backend. Contexto de build: ./frontend
ARG NODE_VERSION=18
ARG NGINX_VERSION=1.30

FROM node:${NODE_VERSION}-alpine AS build
WORKDIR /app

# O Cypress só é usado em testes; não é preciso baixar o binário dele.
ENV CYPRESS_INSTALL_BINARY=0

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY tsconfig.json ./
COPY public/ public/
COPY src/ src/

# Valor gravado no JavaScript durante o build. Por ser um caminho relativo, o
# navegador usa a mesma origem da página, seja qual for o host ou a porta.
ARG REACT_APP_BACKEND_URL=/api
ENV REACT_APP_BACKEND_URL=${REACT_APP_BACKEND_URL}
RUN npm run build

FROM nginx:${NGINX_VERSION}-alpine
COPY nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/build /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1/"]
