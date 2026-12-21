BASE = "https://jsonplaceholder.typicode.com"


async def get_todo(todo_id: int, fetch) -> dict:
    res = await fetch(f"{BASE}/todos/{todo_id}")
    if not res.ok:
        raise RuntimeError(f"HTTP {res.status}")
    return await res.json()


async def main():
    from pyodide.http import pyfetch

    print((await get_todo(1, pyfetch))["title"])
    try:
        await get_todo(999999, pyfetch)
    except Exception as e:
        print(e)
