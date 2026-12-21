export class ListNode {
  val: number;
  next: ListNode | null;

  constructor(val = 0, next: ListNode | null = null) {
    this.val = val;
    this.next = next;
  }
}

export function reverse(head: ListNode | null): ListNode | null {
  let prev: ListNode | null = null;
  let node = head;
  while (node) {
    const following = node.next;
    node.next = prev;
    prev = node;
    node = following;
  }
  return prev;
}
