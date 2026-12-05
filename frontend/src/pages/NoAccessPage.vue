<script setup>
defineProps({ message: { type: String, default: 'Нет доступа' } })
</script>
<template>
  <section><h1>{{ message }}</h1><RouterLink to="/">На главную</RouterLink></section>
</template>
