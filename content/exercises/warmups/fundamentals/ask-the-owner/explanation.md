`defineEmits` is a compiler macro: it becomes the component's `emits` option and gives you `emit`.
`@toggle="toggleTodo"` on the parent compiles to a prop named `onToggle` on the child's vnode.
`emit("toggle", id)` looks up `onToggle` in those vnode props and calls it right away, synchronously, with `id`.
Declaring the event also keeps `onToggle` out of the attributes that fall through to the root `<label>`.

The tempting shortcut, `props.todo.done = !props.todo.done`, works, and that is the problem.
`props` is shallowly read-only, so `props.todo = ...` warns, but `props.todo` is the parent's own reactive object, and writing a field on it goes straight through with no warning.
The parent's list changes, but its `toggleTodo` never runs, so nothing is saved and nothing else that should react to a toggle hears about it.

Rule of thumb: if the child did not create the data, it emits; the owner mutates.
