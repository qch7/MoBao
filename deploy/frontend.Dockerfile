# syntax=docker/dockerfile:1.7
# 前端构建 + Nginx 入口（托管静态文件，反代 /api、/outputs、/storage）。构建上下文为仓库根目录。
ARG NODE_IMAGE=node:26-alpine
ARG NGINX_IMAGE=nginxinc/nginx-unprivileged:1.28-alpine

FROM ${NODE_IMAGE} AS build
ARG NPM_REGISTRY=https://registry.npmjs.org
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund --registry="${NPM_REGISTRY}"
COPY frontend/ ./
RUN npm run build

FROM ${NGINX_IMAGE}
COPY --from=build /src/dist /usr/share/nginx/html
COPY deploy/nginx/snippets/ /etc/nginx/snippets/
# 默认 HTTP 配置；HTTPS 配置由 docker-compose 按 NGINX_CONF 挂载覆盖
COPY deploy/nginx/http.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080 8443
