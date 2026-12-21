With `nickname=None` as the default, the function body receives the same object, `None`, whether the caller omitted the argument or passed `None`.
There is nothing left to tell the two apart.

`object()` allocates a brand new object with no value semantics of its own.
The default is evaluated once when `def` runs, so every omitted call receives that exact object.
`is` compares identity, the object's address, so `nickname is _UNSET` is true only when nothing was passed.
`==` would also work for a bare `object()`, but `is` cannot be fooled by a value with a permissive `__eq__`, and it says what you mean.

Rule of thumb: when `None` is a legitimate value, use a private sentinel for "not given".
PATCH handlers are the classic case: an absent field and a `null` field mean different things.
