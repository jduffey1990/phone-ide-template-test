<script setup>
const props = defineProps({
  todo: { type: Object, required: true },
})
</script>

<template>
  <label>
    <input type="checkbox" :checked="todo.done" @change="toggle" />
    {{ todo.title }}
  </label>
</template>
