// A fake fetch: answers with `status` and `body`, and records the URLs it was asked for.
function _fakeFetch(status: number, body: unknown) {
  const urls: string[] = [];
  const fetchFn = async (url: string) => {
    urls.push(url);
    return new Response(JSON.stringify(body), { status });
  };
  return { fetchFn, urls };
}

test("asks for the right URL", async () => {
  const { fetchFn, urls } = _fakeFetch(200, { id: 7 });
  await getTodo(7, fetchFn);
  expect(urls).toEqual(["https://jsonplaceholder.typicode.com/todos/7"]);
});

test("returns the parsed todo", async () => {
  const todo = { id: 1, title: "write tests", completed: false };
  expect(await getTodo(1, _fakeFetch(200, todo).fetchFn)).toEqual(todo);
});

test("a 404 is an error, even though fetch itself succeeded", async () => {
  await expect(getTodo(999, _fakeFetch(404, {}).fetchFn)).rejects.toThrow("404");
});

test("a 500 is an error too", async () => {
  await expect(getTodo(1, _fakeFetch(500, {}).fetchFn)).rejects.toThrow("500");
});
