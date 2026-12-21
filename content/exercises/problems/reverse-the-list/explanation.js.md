The call stack has no fixed depth you can rely on: it depends on the engine and on how big each frame is.
A recursive reversal that survives 10,000 nodes in one browser can throw `RangeError: Maximum call stack size exceeded` in another, and the loop never can.
