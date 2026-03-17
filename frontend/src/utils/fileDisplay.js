export const getFileTypeLabel = (filename = '') => {
  const ext = String(filename).split('.').pop()?.toLowerCase?.() || ''
  const typeMap = {
    pdf: 'PDF',
    doc: 'Word',
    docx: 'Word',
    ppt: 'PPT',
    pptx: 'PPT',
    xls: 'Excel',
    xlsx: 'Excel',
    txt: '文本',
    jpg: '图片',
    jpeg: '图片',
    png: '图片',
    gif: '图片',
    mp4: '视频',
    avi: '视频',
    mp3: '音频',
    wav: '音频',
  }
  return typeMap[ext] || '文件'
}

export const formatFileSize = (bytes) => {
  const size = Number(bytes)
  if (!Number.isFinite(size) || size <= 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.min(Math.floor(Math.log(size) / Math.log(k)), sizes.length - 1)
  return Math.round((size / Math.pow(k, i)) * 100) / 100 + ' ' + sizes[i]
}

