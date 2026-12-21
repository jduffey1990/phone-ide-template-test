import asyncio


async def fetch_all(ids, fetch):
    return await asyncio.gather(*(fetch(item_id) for item_id in ids))
