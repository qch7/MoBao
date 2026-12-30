import assert from 'node:assert/strict'
import test from 'node:test'
import { filenameFromDisposition } from '../src/utils/download.js'

test('下载文件名优先用 UTF-8 写法，缺失时用回退名', () => {
  const name = encodeURIComponent('教案.docx')
  assert.equal(filenameFromDisposition(`attachment; filename="a.docx"; filename*=UTF-8''${name}`), '教案.docx')
  assert.equal(filenameFromDisposition(`attachment; filename*=UTF-8''${name}; size=1`), '教案.docx')
  assert.equal(filenameFromDisposition('attachment; filename="100%.pdf"'), '100%.pdf')
  assert.equal(filenameFromDisposition("attachment; filename*=UTF-8''%ZZ; filename=b.pdf"), 'b.pdf')
  assert.equal(filenameFromDisposition(undefined, '原名.pdf'), '原名.pdf')
  assert.equal(filenameFromDisposition(''), 'download')
})
