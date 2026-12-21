BASE = "https://jsonplaceholder.typicode.com"


async def get_todo(todo_id: int, fetch) -> dict:
    ...


async def main():
    from pyodide.http import pyfetch

    print((await get_todo(1, pyfetch))["title"])
    try:
        await get_todo(999999, pyfetch)
    except Exception as e:
        print(e)
