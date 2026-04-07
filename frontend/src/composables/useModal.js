import { ref } from 'vue'

/**
 * 统一模态框状态管理
 * @returns {{ visible, mode, data, open, close, openCreate, openEdit }}
 */
export function useModal() {
  const visible = ref(false)
  const mode = ref('create') // 'create' | 'edit'
  const data = ref(null)

  const open = (openMode = 'create', editData = null) => {
    mode.value = openMode
    data.value = editData
    visible.value = true
  }

  const close = () => {
    visible.value = false
    data.value = null
  }

  const openCreate = () => open('create', null)
  const openEdit = (editData) => open('edit', editData)

  return {
    visible,
    mode,
    data,
    open,
    close,
    openCreate,
    openEdit,
  }
}
