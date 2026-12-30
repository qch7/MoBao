# syntax=docker/dockerfile:1.7
# MinIO 官方已不再发布 Docker 镜像，这里从官方源码的最后一个发布标签编译（AGPLv3）。
# 已有 MinIO / S3 兼容存储时可不启用本服务，见 deploy/README.md。
ARG GO_IMAGE=golang:1.24-bookworm
FROM ${GO_IMAGE} AS build
ARG MINIO_RELEASE=RELEASE.2025-10-15T17-29-55Z
ARG GOPROXY=https://proxy.golang.org,direct
ENV CGO_ENABLED=0 GOPROXY=${GOPROXY} GOTOOLCHAIN=auto
WORKDIR /src
RUN git clone --depth 1 --branch "${MINIO_RELEASE}" https://github.com/minio/minio.git . \
 && go build -trimpath -ldflags "-s -w" -o /out/minio .

FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl tini \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10002 --create-home --shell /usr/sbin/nologin minio \
 && mkdir -p /data && chown minio:minio /data
COPY --from=build /out/minio /usr/local/bin/minio
USER minio
EXPOSE 9000 9001
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/minio"]
CMD ["server", "/data", "--console-address", ":9001"]
