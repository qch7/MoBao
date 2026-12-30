#!/usr/bin/env sh
# 生成 deploy/.env：复制模板并为空白的密钥项填入随机值。已有的值不会被覆盖，可重复执行。
set -eu
cd "$(dirname "$0")"

if [ ! -f .env ]; then
    cp .env.example .env
    echo "已创建 deploy/.env"
fi

rand_hex() { openssl rand -hex "$1"; }
# Fernet 密钥：32 字节随机数的 URL 安全 Base64
fernet_key() { openssl rand -base64 32 | tr '+/' '-_'; }

fill() {
    key="$1"; value="$2"
    if grep -q "^${key}=$" .env; then
        tmp=$(mktemp)
        awk -v k="$key" -v v="$value" 'BEGIN{FS=OFS="="} $1==k && $2=="" {print k "=" v; next} {print}' .env > "$tmp"
        cat "$tmp" > .env && rm -f "$tmp"
        echo "已生成 ${key}"
    elif ! grep -q "^${key}=" .env; then
        printf '%s=%s\n' "$key" "$value" >> .env
        echo "已生成 ${key}"
    fi
}

command -v openssl >/dev/null 2>&1 || { echo "需要 openssl"; exit 1; }

fill POSTGRES_PASSWORD "$(rand_hex 24)"
fill REDIS_PASSWORD "$(rand_hex 24)"
fill MINIO_ROOT_PASSWORD "$(rand_hex 24)"
fill JWT_SECRET_KEY "$(rand_hex 48)"
fill DATA_ENCRYPTION_KEY "$(fernet_key)"
fill ADMIN_PASSWORD "$(rand_hex 12)"
chmod 600 .env

if grep -q '^LLM_API_KEY=$' .env; then
    echo "提醒：请编辑 deploy/.env 填写 LLM_API_KEY（以及需要的 Embedding / 搜索配置）"
fi
echo "管理员账号：$(grep '^ADMIN_USERNAME=' .env | cut -d= -f2)，密码见 deploy/.env 中的 ADMIN_PASSWORD"
