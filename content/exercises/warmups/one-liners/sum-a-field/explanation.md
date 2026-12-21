`reduce(fn)` with no second argument takes element 0 as the starting accumulator and begins calling `fn` at element 1.
Here element 0 is a `Line` object, so the first call computes `{ sku: "a", qty: 1 } + 2`.
`+` with an object converts it to the string `"[object Object]"`, and from then on every step is string concatenation.
With one line, `fn` is never called and you get the object itself back.
With no lines, there is nothing to start from and reduce throws `TypeError: Reduce of empty array with no initial value`.

Passing `0` as the second argument makes the accumulator a number from the start, and every element goes through `fn`, including the first.

Rule of thumb: always give reduce a starting value unless the accumulator and the elements are the same type and the array can never be empty.
