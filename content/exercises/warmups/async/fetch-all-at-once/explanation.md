Calling an `async def` function does not run it.
It builds a coroutine object, and nothing happens until something awaits it or hands it to the event loop.

In the loop version, `await fetch(1)` suspends `fetch_all` until fetch 1 is completely done, and only then is `fetch(2)` even created.
The fetches run back to back.

`asyncio.gather(*coroutines)` wraps every coroutine in a Task and schedules all of them on the event loop before waiting on any.
Each time one of them hits an `await`, the loop switches to another, so they overlap.
`gather` stores each result in the slot matching its argument position, so the list comes back in input order no matter which finished first.

Rule of thumb: create all the work first, then wait once.
Reach for `asyncio.as_completed` only when you want results in finish order instead.
