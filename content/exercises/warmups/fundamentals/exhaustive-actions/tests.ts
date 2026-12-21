test("add puts the sku at the end", () => {
  expect(apply(["a"], { type: "add", sku: "b" })).toEqual(["a", "b"])
})

test("remove takes the sku out", () => {
  expect(apply(["a", "b"], { type: "remove", sku: "a" })).toEqual(["b"])
})

test("clear empties the cart", () => {
  expect(apply(["a", "b"], { type: "clear" })).toEqual([])
})

test("an unknown type from the wire throws and names the type", () => {
  const fromServer = JSON.parse('{"type":"refund","sku":"a"}')
  expect(() => apply(["a"], fromServer)).toThrow("refund")
})
