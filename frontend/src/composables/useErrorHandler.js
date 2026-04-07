import { ElMessage } from 'element-plus'

/**
 * 统一错误处理 composable
 * 封装 try-catch + ElMessage 错误提示
 */
export function useErrorHandler() {
  /**
   * 包装一个异步操作，自动捕获错误并显示提示
   * @param {Function} fn - 异步函数
   * @param {string} fallbackMessage - 默认错误提示
   * @param {Object} options - 选项
   * @param {boolean} options.silent - 是否静默（不显示错误提示）
   * @returns {Promise<any>} 操作结果，失败返回 null
   */
  const withErrorHandling = async (fn, fallbackMessage = '操作失败', options = {}) => {
    try {
      return await fn()
    } catch (error) {
      // ElMessageBox 取消时抛出的异常静默处理
      if (error === 'cancel' || error?.toString?.() === 'cancel') return null

      // 请求取消静默处理
      if (error?.name === 'CanceledError') return null

      if (!options.silent) {
        const detail = error?.response?.data?.detail
        const message = detail || error?.message || fallbackMessage
        ElMessage.error(message)
      }
      return null
    }
  }

  return { withErrorHandling }
}
