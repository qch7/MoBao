import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { setImmediate } from 'node:timers/promises'
import { test } from 'node:test'
import vm from 'node:vm'
import { randomUUID } from 'node:crypto'

const source = await readFile(new URL('../src/composables/useGenerationTask.js', import.meta.url), 'utf8')

async function createHook(api) {
  const timers = new Map()
  let nextTimerId = 0
  let unmount
  const context = vm.createContext({
    AbortController,
    crypto: { randomUUID },
    setTimeout(callback) {
      timers.set(++nextTimerId, callback)
      return nextTimerId
    },
    clearTimeout(id) {
      timers.delete(id)
    },
  })
  const vue = new vm.SyntheticModule(['ref', 'computed', 'onUnmounted'], function () {
    this.setExport('ref', value => ({ value }))
    this.setExport('computed', getter => ({ get value() { return getter() } }))
    this.setExport('onUnmounted', callback => { unmount = callback })
  }, { context })
  const apiModule = new vm.SyntheticModule(['coursewareApi'], function () {
    this.setExport('coursewareApi', api)
  }, { context })
  const module = new vm.SourceTextModule(source, { context })
  await module.link(name => name === 'vue' ? vue : apiModule)
  await module.evaluate()
  const updatedFiles = []
  const hook = module.namespace.useGenerationTask(task => { updatedFiles.push(task.id) })
  return {
    hook, timers, updatedFiles,
    unmount: () => unmount(),
    async tick() {
      const [id, callback] = timers.entries().next().value
      timers.delete(id)
      await callback()
      await setImmediate()
    },
  }
}

const runningTask = (id, sessionId = 'session-a') => ({
  id, session_id: sessionId, status: 'running', steps: {},
})

test('initial status failure reconnects and restores the running task', async () => {
  let requests = 0
  const fixture = await createHook({
    async latestTask() {
      if (++requests === 1) throw new Error('connection lost')
      return { data: runningTask('task-a') }
    },
  })
  await fixture.hook.restore('session-a')
  assert.equal(fixture.timers.size, 1)
  assert.equal(fixture.hook.busy.value, true)
  assert.match(fixture.hook.connectionError.value, /自动恢复/)
  await fixture.tick()
  assert.equal(requests, 2)
  assert.equal(fixture.hook.task.value.id, 'task-a')
  assert.equal(fixture.hook.busy.value, true)
  assert.equal(fixture.hook.connectionError.value, '')
  fixture.unmount()
})

test('lost retry response restores the accepted task', async () => {
  let requests = 0
  const fixture = await createHook({
    async latestTask() {
      requests += 1
      return { data: requests === 1
        ? { id: 'failed-task', session_id: 'session-a', status: 'failed', retryable: true, steps: {} }
        : runningTask('retry-task') }
    },
    async retryTask() { throw new Error('response lost') },
  })
  await fixture.hook.restore('session-a')
  await assert.rejects(fixture.hook.retry(), /response lost/)
  assert.equal(fixture.hook.task.value.id, 'retry-task')
  assert.equal(fixture.hook.busy.value, true)
  assert.equal(fixture.timers.size, 1)
  fixture.unmount()
})

test('late submission response does not overwrite another session', async () => {
  let resolveSubmission
  const fixture = await createHook({
    async latestTask(sessionId) {
      return { data: sessionId === 'session-a' ? null : {
        id: 'task-b', session_id: 'session-b', status: 'completed', steps: { word: { file_ids: ['file-b'] } },
      } }
    },
    createTask() { return new Promise(resolve => { resolveSubmission = resolve }) },
  })
  await fixture.hook.restore('session-a')
  const submitting = fixture.hook.submit({ session_id: 'session-a' })
  await fixture.hook.restore('session-b')
  resolveSubmission({ data: { id: 'task-a', status: 'completed', steps: { ppt: { file_ids: ['file-a'] } } } })
  await submitting
  assert.equal(fixture.hook.task.value.id, 'task-b')
  assert.deepEqual(fixture.updatedFiles, ['task-b'])
  fixture.unmount()
})

test('edit is submitted as a queued task and polled until it finishes', async () => {
  const submitted = []
  const fixture = await createHook({
    async latestTask() { return { data: null } },
    async createEditTask(request, requestId) {
      submitted.push([request, requestId])
      return { data: runningTask('edit-task') }
    },
    async getTask(id) {
      return { data: { id, session_id: 'session-a', status: 'completed', steps: { word: { file_ids: ['file-v2'] } } } }
    },
  })
  await fixture.hook.restore('session-a')
  await fixture.hook.submitEdit({ session_id: 'session-a', modification: '补充例题' })
  assert.equal(submitted.length, 1)
  assert.ok(submitted[0][1])
  assert.equal(fixture.hook.busy.value, true)
  await fixture.tick()
  assert.equal(fixture.hook.busy.value, false)
  assert.deepEqual(fixture.updatedFiles, ['edit-task'])
  fixture.unmount()
})

test('unmount cancels automatic status restoration', async () => {
  let signal
  const fixture = await createHook({
    async latestTask(sessionId, requestSignal) {
      signal = requestSignal
      throw new Error('connection lost')
    },
  })
  await fixture.hook.restore('session-a')
  assert.equal(fixture.timers.size, 1)
  fixture.unmount()
  assert.equal(fixture.timers.size, 0)
  assert.equal(signal.aborted, true)
})
