The engine runs one task (a macrotask: the script itself, a timer callback, a message) to completion.
When the call stack is empty, it drains the microtask queue completely, including microtasks queued by other microtasks, and only then picks the next task.

So:

1. `sync 1` and `sync 2` run first, as part of the current task.
2. `setTimeout` puts its callback on the timer queue; even with 0 ms it is a new task.
3. `.then` on an already-resolved promise queues its callback as a microtask right away, and `queueMicrotask` queues one directly. They run in the order they were queued.
4. Only after the microtask queue is empty does the timer's task run.

Rule of thumb: everything promise-shaped happens before the next timer, click, or network callback.
A microtask that keeps queueing microtasks starves rendering and timers entirely.
