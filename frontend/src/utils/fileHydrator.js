const toArray = (value) => {
  if (Array.isArray(value)) return value
  if (!value) return []
  return [value]
}

export const createFileHydrator = ({ fileApi, getFileTypeLabel }) => {
  const fileCache = new Map()

  const hydrate = async (ids) => {
    const uniqueIds = [...new Set(toArray(ids).filter(Boolean))]
    const missingIds = uniqueIds.filter((id) => !fileCache.has(id))
    if (missingIds.length === 0) return

    const fileRes = await fileApi.getBatch(missingIds).catch(() => ({ data: [] }))
    const fileList = fileRes.data || []
    fileList.forEach((f) => {
      if (f?.id) fileCache.set(f.id, f)
    })
  }

  const filesFromAttachments = (attachments) => {
    return toArray(attachments).filter(Boolean).map((fid) => {
      const f = fileCache.get(fid)
      if (!f) return { id: fid, name: fid, size: 0, type: '文件' }
      return {
        id: f.id,
        name: f.filename,
        size: f.file_size ?? 0,
        type: f.file_type || getFileTypeLabel(f.filename),
      }
    })
  }

  return { hydrate, filesFromAttachments, fileCache }
}

