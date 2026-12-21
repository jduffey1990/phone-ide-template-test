type FetchFn = (url: string, init?: RequestInit) => Promise<Response>;
type Todo = { id: number; title: string; completed: boolean };

const BASE = "https://jsonplaceholder.typicode.com";

export async function getTodo(id: number, fetchFn: FetchFn): Promise<Todo> {
  const res = await fetchFn(`${BASE}/todos/${id}`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function main() {
  const todo = await getTodo(1, fetch);
  console.log(todo.title);
  await getTodo(999999, fetch).catch((e) => console.log(e.message));
}
