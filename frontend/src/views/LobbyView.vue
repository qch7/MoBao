<template>
  <div class="lobby-container">
    <div class="lobby-bg"></div>
    <header class="lobby-header">
      <h1>欢迎来到AI智能教辅大厅</h1>
      <p>请选择您想要体验的功能</p>
    </header>
    <main class="lobby-main">
      <div class="lobby-cards">
        <router-link class="lobby-card" to="/chat">
          <h2>AI 聊天</h2>
          <p>与AI进行智能对话，获取学习帮助</p>
        </router-link>
        <router-link class="lobby-card" to="/knowledge">
          <h2>知识库</h2>
          <p>浏览和管理您的知识内容</p>
        </router-link>
        <router-link class="lobby-card" to="/profile">
          <h2>个人中心</h2>
          <p>查看和编辑您的个人信息</p>
        </router-link>
        <router-link class="lobby-card" to="/preview">
          <h2>课件预览</h2>
          <p>预览和管理生成的课件内容</p>
        </router-link>
      </div>
    </main>
  </div>
</template>

<script>
export default {
  name: "LobbyView",
};
</script>

<style scoped>
.lobby-container {
  min-height: 100vh;
  padding: 0 48px 64px;
  display: flex;
  flex-direction: column;
  background: radial-gradient(circle at top, rgba(99, 102, 241, 0.12), transparent 45%),
    linear-gradient(180deg, #eef2ff 0%, #f8fafc 100%);
  position: relative;
  overflow: hidden;
}
.lobby-bg {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
}
.lobby-bg::before,
.lobby-bg::after {
  content: '';
  position: absolute;
  border-radius: 50%;
  filter: blur(90px);
}
.lobby-bg::before {
  width: 520px;
  height: 520px;
  background: radial-gradient(circle, rgba(138, 43, 226, 0.14), transparent);
  top: -90px;
  left: 10%;
}
.lobby-bg::after {
  width: 360px;
  height: 360px;
  background: radial-gradient(circle, rgba(34, 197, 94, 0.12), transparent);
  bottom: 12%;
  right: 8%;
}
.lobby-header {
  position: relative;
  z-index: 1;
  text-align: center;
  padding: 3rem 1rem 1.5rem;
}
.lobby-header h1 {
  margin: 0 0 0.5rem 0;
  font-size: 2.5rem;
  font-weight: 800;
  color: #1f2937;
}
.lobby-header p {
  margin: 0;
  font-size: 1.2rem;
  color: #4b5563;
}
.lobby-main {
  position: relative;
  z-index: 1;
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}
.lobby-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 1.5rem;
  width: 100%;
  max-width: 980px;
  margin-top: 2rem;
}
.lobby-card {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: flex-start;
  min-height: 170px;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.88);
  border: 1px solid rgba(156, 163, 175, 0.22);
  box-shadow: 0 12px 24px rgba(15, 23, 42, 0.08);
  padding: 1.6rem 1.2rem;
  text-decoration: none;
  color: #111827;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
}
.lobby-card:hover {
  transform: translateY(-5px);
  border-color: rgba(99, 102, 241, 0.45);
  box-shadow: 0 15px 36px rgba(99, 102, 241, 0.2);
}
.lobby-card h2 {
  margin: 0 0 0.4rem 0;
  font-size: 1.45rem;
  font-weight: 700;
  color: #4f46e5;
}
.lobby-card p {
  margin: 0;
  font-size: 1rem;
  color: #475569;
}
</style>
