<script setup>
import { computed, ref, watch, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { adminListParams, pagination } from '../utils/admin.js'
import MessageDialog from './MessageDialog.vue'
const props = defineProps({ kind: String, fetchItems: Function, busy: Boolean })
const route = useRoute(), router = useRouter()
const items = ref([]), total = ref(0), loading = ref(false), failed = ref(false), search = ref(''), messages = ref(null)
const params = computed(() => adminListParams(props.kind, route.query))
const pages = computed(() => pagination(total.value, params.value.offset))
let timer, generation = 0
function update(changes) {
  clearTimeout(timer)
  const { limit, offset, ...query } = adminListParams(props.kind, { ...params.value, query: search.value, offset: 0, ...changes })
  if (offset) query.offset = offset
  void router.replace({ path: route.path, query })
}
function queue() { clearTimeout(timer); timer = setTimeout(() => update({}), 300) }
function showError(error) { if (!error.handled) messages.value?.show(error.detail || error.message) }
async function load() {
  const current = ++generation
  loading.value = true; failed.value = false
  try {
    const data = await props.fetchItems(params.value)
    if (current !== generation) return
    const last = pagination(data.total, params.value.offset).lastOffset
    if (params.value.offset > last) { update({ offset: last }); return }
    items.value = data.items; total.value = data.total
  } catch (error) { if (current === generation) { failed.value = true; showError(error) } }
  finally { if (current === generation) loading.value = false }
}
watch(() => route.query, () => { search.value = params.value.query || ''; clearTimeout(timer); load() }, { immediate: true })
onBeforeUnmount(() => { clearTimeout(timer); generation++ })
defineExpose({ load, showError })
</script>
<template>
  <div class="filters">
    <label v-if="kind !== 'actions'">Поиск<input v-model="search" type="search" :disabled="busy" @input="queue"></label>
    <slot name="filters" :params="params" :update="update" />
  </div>
  <p v-if="loading">Загрузка…</p>
  <button v-else-if="failed" @click="load">Повторить</button>
  <template v-else>
    <p v-if="!items.length">Ничего не найдено</p>
    <slot v-else :items="items" />
    <div class="actions">
      <button :disabled="busy || !pages.hasPrevious" @click="update({ offset: pages.previous })">Назад</button>
      <span>Страница {{ pages.page }} из {{ pages.pages }} · Всего: {{ total }}</span>
      <button :disabled="busy || !pages.hasNext" @click="update({ offset: pages.next })">Вперёд</button>
    </div>
  </template>
  <MessageDialog ref="messages" />
</template>
