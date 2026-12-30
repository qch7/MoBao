import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import test from 'node:test'

const src = new URL('../src/', import.meta.url)

test('模板用到的 Element Plus 组件都在 main.js 注册', () => {
  const main = readFileSync(new URL('main.js', src), 'utf8')
  const registered = main.slice(main.indexOf('const elementComponents'))
  const used = new Set()
  for (const file of readdirSync(src, { recursive: true })) {
    if (!file.endsWith('.vue')) continue
    const text = readFileSync(new URL(file.replaceAll('\\', '/'), src), 'utf8')
    for (const [, name] of text.matchAll(/<(el-[a-z-]+)/g)) {
      used.add(name.replace(/(^|-)([a-z])/g, (_, _dash, letter) => letter.toUpperCase()))
    }
    assert.doesNotMatch(text, /\sv-loading/, `${file} 用到 v-loading，需要先注册该指令`)
  }
  assert.ok(used.size > 0)
  const missing = [...used].filter(name => !new RegExp(`\\b${name}\\b`).test(registered))
  assert.deepEqual(missing, [])
})
