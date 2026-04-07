/**
 * 通用格式化工具函数
 */

/**
 * 根据文件名后缀返回文件类型标签
 */
export const getFileTypeLabel = (filename) => {
  if (!filename) return '文件'
  const ext = filename.split('.').pop().toLowerCase()
  const typeMap = {
    pdf: 'PDF', doc: 'Word', docx: 'Word', ppt: 'PPT', pptx: 'PPT',
    xls: 'Excel', xlsx: 'Excel', txt: '文本',
    jpg: '图片', jpeg: '图片', png: '图片', gif: '图片',
    mp4: '视频', avi: '视频', mp3: '音频', wav: '音频',
  }
  return typeMap[ext] || '文件'
}

/**
 * 将字节数格式化为可读字符串
 */
export const formatFileSize = (bytes) => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
}
