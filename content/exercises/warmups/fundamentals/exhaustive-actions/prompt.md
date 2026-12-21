`apply` returns the cart after the action, and handles every action type the code knows about.

Actions arrive as JSON from another service, which may start sending a type this code has never heard of, like `{ type: "refund" }`.
That must throw an `Error` whose message contains the unknown type, instead of returning `undefined`.

Keep the compiler's exhaustiveness check working too.
