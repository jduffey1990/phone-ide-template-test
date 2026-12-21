test("two lines add up", () => {
  expect(totalQty([{ sku: "a", qty: 2 }, { sku: "b", qty: 3 }])).toBe(5)
})

test("one line is just its quantity, not the line object", () => {
  expect(totalQty([{ sku: "a", qty: 4 }])).toBe(4)
})

test("three lines add up to a number, not a string", () => {
  expect(totalQty([{ sku: "a", qty: 1 }, { sku: "b", qty: 2 }, { sku: "c", qty: 3 }])).toBe(6)
})

test("no lines is 0, not a TypeError", () => {
  expect(totalQty([])).toBe(0)
})
