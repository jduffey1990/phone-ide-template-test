async def fetch_all(ids, fetch):
    return [await fetch(item_id) for item_id in ids]
