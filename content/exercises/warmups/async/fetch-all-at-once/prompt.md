`fetch_all` works, but it waits for each fetch to finish before starting the next one.

Change it so every fetch is in flight at the same time.
The result must still be in the same order as `ids`, even when a later fetch finishes first.

`await fetch_all([1, 2, 3], fetch)` returns `[fetch(1)'s result, fetch(2)'s result, fetch(3)'s result]`.
