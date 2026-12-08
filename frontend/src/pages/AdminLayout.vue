<template>
  <section>
    <h1>Администрирование</h1>
    <nav class="admin-tabs" aria-label="Разделы администрирования">
      <RouterLink to="/admin" exact-active-class="active-tab">Сводка</RouterLink>
      <RouterLink to="/admin/users" active-class="active-tab">Пользователи</RouterLink>
      <RouterLink to="/admin/forms" active-class="active-tab">Формы</RouterLink>
      <RouterLink to="/admin/library" active-class="active-tab">Библиотека</RouterLink>
      <RouterLink to="/admin/actions" active-class="active-tab">Журнал</RouterLink>
    </nav>
    <RouterView />
  </section>
</template>
