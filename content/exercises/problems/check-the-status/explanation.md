`fetch` returns a promise that settles as soon as response headers arrive.
It rejects only when there is no response at all: DNS failure, refused connection, CORS block, or an abort.
A 404 or a 500 is still a response, so the promise resolves with a `Response` whose `ok` is `false` and whose `status` holds the code.

If you skip the check, `res.json()` happily parses the error body (here `{}`) and the caller gets a todo that is not a todo.

Rule of thumb: every `fetch` is followed by `if (!res.ok) throw ...` before you read the body.
Client libraries that throw on an error status do this for you, which is why the habit gets lost.
