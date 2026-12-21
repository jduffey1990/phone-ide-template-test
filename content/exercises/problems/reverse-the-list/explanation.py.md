CPython's default recursion limit is 1,000, so a recursive reversal raises `RecursionError` on the 10,000-node list.

Tuple assignment can do the whole step at once, `node.next, prev, node = prev, node, node.next`, because the right side is evaluated in full before anything is assigned.
