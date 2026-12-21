function snippet(log) {
  log("sync 1")
  setTimeout(() => log("timeout"), 0)
  Promise.resolve().then(() => log("then"))
  queueMicrotask(() => log("microtask"))
  log("sync 2")
}

const predicted = ["sync 1", "sync 2", "then", "microtask", "timeout"]
