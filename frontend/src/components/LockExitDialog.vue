<script setup>
import { ref, onBeforeUnmount } from 'vue'
import { collaborationText as text } from '../utils/collaboration.js'
const dialog = ref(null)
let resolveAnswer = null
function ask() { return new Promise(resolve => { resolveAnswer = resolve; dialog.value.showModal() }) }
function finish(answer) { dialog.value?.close(); const resolve = resolveAnswer; resolveAnswer = null; resolve?.(answer) }
onBeforeUnmount(() => finish('stay'))
defineExpose({ ask })
</script>
<template><dialog ref="dialog" :aria-label="text.exit" @cancel.prevent="finish('stay')">
<p>{{ text.exit }}</p><div class="actions">
<button @click="finish('release')">{{ text.release }}</button><button @click="finish('keep')">{{ text.keep }}</button><button autofocus @click="finish('stay')">{{ text.stay }}</button>
</div></dialog></template>
