<template>
  <section>
    <h1>Администрирование</h1>
    <nav class="admin-tabs" aria-label="Разделы администрирования">
      <RouterLink to="/admin" exact-active-class="active-tab">Сводка</RouterLink>
      <RouterLink to="/admin/users" active-class="active-tab">Пользователи</RouterLink>
    </nav>
    <RouterView />
  </section>
</template>
