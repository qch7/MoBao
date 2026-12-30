/** 从 Content-Disposition 取文件名，优先 RFC 5987 的 UTF-8 写法。 */
export function filenameFromDisposition(disposition, fallback = 'download') {
  const encoded = disposition?.match(/filename\*=UTF-8''([^;\n]+)/i)
  if (encoded) {
    try {
      return decodeURIComponent(encoded[1].trim())
    } catch { /* 编码不合法时改用普通写法 */ }
  }
  const plain = disposition?.match(/filename="?([^";\n]+)"?/i)
  return plain ? plain[1].trim() : fallback || 'download'
}

export function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

/** 保存 axios 的 blob 响应。 */
export function saveResponse(response, fallback) {
  saveBlob(response.data, filenameFromDisposition(response.headers?.['content-disposition'], fallback))
}
