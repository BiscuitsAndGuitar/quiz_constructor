import test from 'node:test'
import assert from 'node:assert/strict'
import { createPinia, setActivePinia } from 'pinia'
import { useAiNoticeStore } from './aiNotice.js'
test('Сообщение ИИ: одно получение, warnings списком, без сохранения после перезагрузки', () => {
  setActivePinia(createPinia())
  const store = useAiNoticeStore(), warnings = ['Первое', 'Второе']
  store.set({ form_id: 12, warnings })
  warnings.push('Не должно попасть')
  assert.deepEqual(store.take('12'), { formId: '12', warnings: ['Первое', 'Второе'] })
  assert.equal(store.take(12), null)
  store.set({ form_id: 13, warnings: [] })
  assert.equal(store.take(12), null)
  assert.equal(store.take(13), null)
  store.set({ form_id: 12, warnings: [] })
  setActivePinia(createPinia())
  assert.equal(useAiNoticeStore().take(12), null)
})
