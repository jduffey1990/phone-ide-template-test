On the phone, Python reaches the network through `pyodide.http.pyfetch`, a thin wrapper over the same `fetch`, so it behaves the same way: a 404 resolves normally, with `response.ok` false and `response.status` set.
`response.raise_for_status()` does the check for you and raises an `OSError`.

`urllib` raises `HTTPError` on an error status by itself, and so does the `fetch_json` helper other problems use, which is why the check is easy to forget when the client changes.
