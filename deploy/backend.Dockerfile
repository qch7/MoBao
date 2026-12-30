# syntax=docker/dockerfile:1.7
# 墨宝后端镜像：API 与生成 Worker 共用。构建上下文为仓库根目录。
#   docker compose -f deploy/docker-compose.yml build
ARG PYTHON_IMAGE=python:3.12-slim-bookworm
ARG NODE_IMAGE=node:26-bookworm-slim

# ---------- pptxgenjs 运行时（Agent / Codex PPT 引擎） ----------
FROM ${NODE_IMAGE} AS pptx-runtime
ARG NPM_REGISTRY=https://registry.npmjs.org
WORKDIR /runtime
COPY backend/pptxgenjs/package.json backend/pptxgenjs/package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund --registry="${NPM_REGISTRY}"

FROM ${NODE_IMAGE} AS node

# ---------- 运行镜像 ----------
FROM ${PYTHON_IMAGE}
ARG APT_MIRROR=
ARG PIP_INDEX_URL=https://pypi.org/simple
# 教材视觉检索（ColQwen2）默认不装；设为 true 时先装 CPU 版 torch，避免下载数 GB 的 CUDA 依赖
ARG INSTALL_TEXTBOOK_SEARCH=false
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HOME=/home/mobao \
    LANG=C.UTF-8 \
    TZ=Asia/Shanghai

# LibreOffice：.ppt 转换与 PPT 转 PDF 预览；中文字体：避免预览方块字；ffmpeg：音视频解析
RUN if [ -n "$APT_MIRROR" ]; then \
        sed -i "s|http://deb.debian.org|${APT_MIRROR}|g" /etc/apt/sources.list.d/debian.sources; \
    fi \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
        libreoffice-impress libreoffice-writer libreoffice-calc \
        fonts-noto-cjk fonts-noto-core fontconfig \
        ffmpeg tini ca-certificates tzdata \
 && rm -rf /var/lib/apt/lists/*

# 生成的课件默认使用“微软雅黑”，Linux 上映射到思源黑体（Noto Sans CJK SC）
COPY deploy/fontconfig/99-mobao-fonts.conf /etc/fonts/conf.d/99-mobao-fonts.conf
RUN fc-cache -f

COPY --from=node /usr/local/bin/node /usr/local/bin/node

WORKDIR /app/backend
COPY backend/requirements.txt backend/requirements-textbook.txt backend/constraints.txt ./
RUN pip install --index-url "${PIP_INDEX_URL}" -r requirements.txt -c constraints.txt \
 && if [ "$INSTALL_TEXTBOOK_SEARCH" = "true" ]; then \
        pip install --index-url "${TORCH_INDEX_URL}" --extra-index-url "${PIP_INDEX_URL}" torch -c constraints.txt \
     && pip install --index-url "${PIP_INDEX_URL}" -r requirements-textbook.txt -c constraints.txt; \
    fi

COPY backend/ ./
COPY --from=pptx-runtime /runtime/node_modules ./pptxgenjs/node_modules

RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin mobao \
 && mkdir -p /app/backend/data /app/backend/pptxgenjs/output /app/logs \
 && chown -R mobao:mobao /app/backend/data /app/backend/pptxgenjs/output /app/logs /home/mobao

USER mobao
EXPOSE 8000
ENTRYPOINT ["/usr/bin/tini", "--"]
# 单进程运行：登录限流计数保存在进程内；生成任务由独立的 worker 服务执行
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "30"]
