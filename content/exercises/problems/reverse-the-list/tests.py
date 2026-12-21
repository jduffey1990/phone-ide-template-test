def build(values):
    head = None
    for v in reversed(values):
        head = ListNode(v, head)
    return head


def values(head):
    out = []
    while head:
        out.append(head.val)
        head = head.next
    return out


def test_three():
    """[1, 2, 3] becomes [3, 2, 1]"""
    assert values(reverse(build([1, 2, 3]))) == [3, 2, 1]


def test_same_nodes():
    """The nodes are reused: the old tail is the new head"""
    head = build([1, 2])
    tail = head.next
    assert reverse(head) is tail


def test_old_head_is_tail():
    """The old head now ends the list"""
    head = build([1, 2, 3])
    reverse(head)
    assert head.next is None


def test_empty():
    """An empty list stays empty"""
    assert reverse(None) is None


def test_single():
    """A single node is its own reverse"""
    assert values(reverse(build([7]))) == [7]


def test_long():
    """10,000 nodes"""
    assert values(reverse(build(list(range(10_000))))) == list(range(9_999, -1, -1))
