`TodoItem` shows one todo from a list that its parent owns and saves.
The parent renders it like this:

```vue
<TodoItem v-for="t in todos" :key="t.id" :todo="t" @toggle="toggleTodo" />
```

`toggleTodo(id)` in the parent flips `done` and saves.

The checkbox already calls `toggle` when it changes, but `toggle` does not exist yet.
Write it in the script block, after `defineProps`, so the checkbox works without the child changing the todo itself.
