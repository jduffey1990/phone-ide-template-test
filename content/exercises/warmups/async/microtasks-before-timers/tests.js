// Runs snippet for real and waits until its timer has fired too.
async function actualOrder() {
  const seen = []
  snippet((message) => seen.push(message))
  await new Promise((resolve) => setTimeout(resolve, 0))
  return seen
}

test("all five lines are predicted", () => {
  expect([...predicted].sort()).toEqual(["microtask", "sync 1", "sync 2", "then", "timeout"])
})

test("your prediction matches what actually ran", async () => {
  expect(predicted).toEqual(await actualOrder())
})
