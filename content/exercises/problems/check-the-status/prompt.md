Load one todo from `https://jsonplaceholder.typicode.com/todos/<id>` and return the parsed JSON.

If the server answers with an error status, raise an error whose message includes the status code, for example `HTTP 404`.

The HTTP function you are given works like the browser's `fetch`: it resolves with a response for every status the server sends.
Tests pass a fake one; Run passes the real one, so you can try it live.
