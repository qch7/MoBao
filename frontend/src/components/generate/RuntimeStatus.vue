<template>
  <details class="runtime-status" :open="degraded">
    <summary>
      <span>{{ title }}</span>
      <button type="button" :disabled="loading" @click.prevent="refresh">{{ loading ? '检查中…' : '刷新状态' }}</button>
    </summary>
    <ul>
      <li v-for="item in components" :key="item.id">
        <strong>{{ item.label }}</strong>
        <span :class="item.status">{{ statusLabel(item.status) }}</span>
        <span>{{ item.message }}</span>
      </li>
    </ul>
    <p v-if="error" role="status">{{ error }}</p>
  </details>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { systemApi } from '../../api'

const components = ref([])
const loading = ref(false)
const error = ref('')
const degraded = computed(() => Boolean(error.value) || components.value.some(item => item.status === 'unavailable'))
const title = computed(() => degraded.value ? '部分服务需要配置，展开查看详情' : '运行环境状态')
const statusLabel = (status) => ({ ready: '正常', configured: '已配置', unavailable: '待处理' }[status] || status)

const refresh = async () => {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    components.value = (await systemApi.status()).data.components || []
  } catch {
    error.value = '无法获取运行状态，请检查后端连接。'
  } finally {
    loading.value = false
  }
}

onMounted(refresh)
</script>

<style scoped>
.runtime-status {
  margin-bottom: 16px;
  padding: 12px 16px;
  border: 1px solid var(--border-color, #ddd);
  border-radius: 12px;
  background: rgba(255, 252, 245, 0.9);
  font-size: 13px;
}
summary {
  cursor: pointer;
}
summary button {
  float: right;
  background: transparent;
  border: 0;
  color: #a73535;
  cursor: pointer;
}
ul {
  list-style: none;
  padding: 0;
  margin: 12px 0 0;
}
li {
  display: grid;
  grid-template-columns: 100px 50px 1fr;
  gap: 10px;
  padding: 6px 0;
  overflow-wrap: anywhere;
}
.ready {
  color: #347852;
}
.unavailable, p {
  color: #a73535;
}
.configured {
  color: #7f672e;
}
@media (max-width: 600px) {
  li {
    grid-template-columns: 1fr 60px;
  }
  li > span:last-child {
    grid-column: 1 / -1;
  }
}
</style>
