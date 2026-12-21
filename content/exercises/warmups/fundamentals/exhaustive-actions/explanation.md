A `switch` with no matching `case` and no `default` just falls out the bottom, and a function that falls off its end returns `undefined`.
The types said that could not happen, but the types describe what the code expects, not what the network sends.

In the `default` branch, TypeScript has narrowed `action` by removing every handled member of the union, so its type is `never`.
Assigning it to a `never` variable compiles only while that stays true: add a fourth action type to the union without a `case`, and this line becomes a compile error that points you at the missing branch.
At runtime the same branch is reachable by bad data, and the `throw` makes that failure visible right at the boundary, with the offending value in the message.

Rule of thumb: every switch over a discriminant gets a `default` that both proves exhaustiveness to the compiler and throws for the runtime.
