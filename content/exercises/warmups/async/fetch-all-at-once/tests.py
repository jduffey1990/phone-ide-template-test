import asyncio


def make_fetch(steps):
    """A fake fetch: item n takes steps[n] turns of the event loop, and we record overlap."""
    state = {"in_flight": 0, "peak": 0, "finished": []}

    async def fetch(item_id):
        state["in_flight"] += 1
        state["peak"] = max(state["peak"], state["in_flight"])
        for _ in range(steps[item_id]):
            await asyncio.sleep(0)
        state["in_flight"] -= 1
        state["finished"].append(item_id)
        return f"item {item_id}"

    return fetch, state


async def test_runs_together():
    """All three fetches are in flight at once"""
    fetch, state = make_fetch({1: 1, 2: 1, 3: 1})
    await fetch_all([1, 2, 3], fetch)
    assert state["peak"] == 3


async def test_order_follows_ids():
    """Results follow ids, not finish order"""
    fetch, state = make_fetch({1: 3, 2: 2, 3: 1})
    result = await fetch_all([1, 2, 3], fetch)
    assert list(result) == ["item 1", "item 2", "item 3"]


async def test_last_finishes_first():
    """The quickest fetch is not held up by the slow ones"""
    fetch, state = make_fetch({1: 3, 2: 2, 3: 1})
    await fetch_all([1, 2, 3], fetch)
    assert state["finished"] == [3, 2, 1]


async def test_empty():
    """No ids, no fetches"""
    fetch, state = make_fetch({})
    assert list(await fetch_all([], fetch)) == []
