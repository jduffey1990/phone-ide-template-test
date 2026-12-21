import json


class FakeResponse:
    """What the HTTP function resolves with: ok, status, and a body that can be read only once."""

    def __init__(self, status, body_text):
        self.status = status
        self.ok = 200 <= status < 300
        self._body = body_text
        self._used = False

    def _read(self):
        if self._used:
            raise OSError("Response body is already used")
        self._used = True
        return self._body

    async def text(self):
        return self._read()

    async def json(self):
        return json.loads(self._read())


def fake_fetch(status, body):
    """A fake fetch: answers with `status` and `body`, and records the URLs it was asked for."""
    urls = []

    async def fetch(url, **kwargs):
        urls.append(url)
        return FakeResponse(status, json.dumps(body))

    return fetch, urls


async def error_of(awaitable):
    """The message of the error this raises, or a note that it did not raise."""
    try:
        result = await awaitable
    except Exception as e:
        return str(e)
    return f"no error, returned {result!r}"


async def test_right_url():
    """Asks for the right URL"""
    fetch, urls = fake_fetch(200, {"id": 7})
    await get_todo(7, fetch)
    assert urls == ["https://jsonplaceholder.typicode.com/todos/7"]


async def test_returns_todo():
    """Returns the parsed todo"""
    todo = {"id": 1, "title": "write tests", "completed": False}
    fetch, _ = fake_fetch(200, todo)
    assert await get_todo(1, fetch) == todo


async def test_404():
    """A 404 is an error, even though fetch itself succeeded"""
    fetch, _ = fake_fetch(404, {})
    assert "404" in await error_of(get_todo(999, fetch))


async def test_500():
    """A 500 is an error too"""
    fetch, _ = fake_fetch(500, {})
    assert "500" in await error_of(get_todo(1, fetch))
