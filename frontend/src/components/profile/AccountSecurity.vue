<template>
  <section class="card anim-4">
    <div class="card-title">
      <span class="icon-seal">安</span>
      账号安全
    </div>
    <div class="security-item">
      <div class="security-info">
        <span class="security-title">登录密码</span>
        <span class="security-desc">已设置，建议定期更换密码</span>
      </div>
      <button class="btn btn-ghost btn-sm">修改密码</button>
    </div>
    <div class="security-item">
      <div class="security-info">
        <span class="security-title">API 密钥管理</span>
        <span class="security-desc">管理您的大模型 API 密钥</span>
      </div>
      <button class="btn btn-ghost btn-sm">管理密钥</button>
    </div>
  </section>
</template>

<style scoped>
/* ===== 卡片 ===== */
.card {
  background: var(--bg-card);
  backdrop-filter: blur(12px);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg, 16px);
  padding: 28px 32px;
  transition: var(--transition);
  position: relative;
  margin-bottom: 24px;
}

.card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 24px;
  right: 24px;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--amber), transparent);
  opacity: 0;
  transition: opacity 0.4s ease;
}

.card:hover {
  border-color: var(--border-strong);
  box-shadow: var(--shadow-md);
}

.card:hover::before {
  opacity: 0.6;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 2px;
  margin-bottom: 20px;
  color: var(--ink-black);
}

.card-title .icon-seal {
  width: 24px;
  height: 24px;
  border: 2px solid var(--cinnabar);
  border-radius: 3px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  color: var(--cinnabar);
  font-weight: 700;
  transform: rotate(-3deg);
}

/* ===== 安全 ===== */
.security-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 0;
}

.security-item + .security-item {
  border-top: 1px solid var(--border-color);
}

.security-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.security-title {
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 1px;
}

.security-desc {
  font-size: 12px;
  color: var(--text-muted);
}

/* ===== 按钮 ===== */
.btn {
  border: none;
  padding: 8px 24px;
  border-radius: var(--radius-sm, 6px);
  font-family: var(--font-body);
  font-weight: 700;
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
  letter-spacing: 2px;
}

.btn-ghost {
  background: transparent;
  border: 1.5px solid var(--border-strong);
  color: var(--text-primary);
}

.btn-ghost:hover {
  border-color: var(--indigo);
  color: var(--indigo);
  background: var(--indigo-glow);
}

.btn-sm {
  padding: 4px 14px;
  font-size: 11px;
  letter-spacing: 1px;
}

/* ===== 动画 ===== */
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(24px); }
  to { opacity: 1; transform: translateY(0); }
}

.anim-4 { animation: fadeInUp 0.6s 0.35s ease both; }
</style>
