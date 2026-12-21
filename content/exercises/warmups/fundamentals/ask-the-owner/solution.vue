<script setup>
const props = defineProps({
  todo: { type: Object, required: true },
})

const emit = defineEmits(["toggle"])

function toggle() {
  emit("toggle", props.todo.id)
}
</script>

<template>
  <label>
    <input type="checkbox" :checked="todo.done" @change="toggle" />
    {{ todo.title }}
  </label>
</template>
