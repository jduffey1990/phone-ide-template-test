function _build(values: number[]): ListNode | null {
  let head: ListNode | null = null;
  for (let i = values.length - 1; i >= 0; i--) head = new ListNode(values[i], head);
  return head;
}

function _values(head: ListNode | null): number[] {
  const out: number[] = [];
  for (let node = head; node; node = node.next) out.push(node.val);
  return out;
}

test("[1, 2, 3] becomes [3, 2, 1]", () => {
  expect(_values(reverse(_build([1, 2, 3])))).toEqual([3, 2, 1]);
});

test("the nodes are reused: the old tail is the new head", () => {
  const head = _build([1, 2]);
  const tail = head ? head.next : null;
  expect(reverse(head) === tail).toBe(true);
});

test("the old head now ends the list", () => {
  const head = _build([1, 2, 3]);
  reverse(head);
  expect(head ? head.next : undefined).toBe(null);
});

test("an empty list stays empty", () => {
  expect(reverse(null)).toBe(null);
});

test("a single node is its own reverse", () => {
  expect(_values(reverse(_build([7])))).toEqual([7]);
});

test("10,000 nodes", () => {
  const up = Array.from({ length: 10000 }, (_, i) => i);
  expect(_values(reverse(_build(up)))).toEqual([...up].reverse());
});
