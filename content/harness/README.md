# Check harness

One harness, three files, shared by the Mac verifier (`content/tools/verify.py`) and the on-device runner (a Web Worker in `editor/`).
Load these files as they are: no build step, no dependencies, no Node-only or browser-only APIs.
A check means the same thing in both places because the same code runs it.

Every check returns the CheckResult shape from Contract 4:

```ts
type CheckResult = {
  status: "done" | "error" | "timeout" | "unsupported"
  results: { name: string; passed: boolean; message?: string }[]
  stdout: string
  error?: string
}
```

The harness returns only `done` or `error`.
`timeout` and `unsupported` belong to the caller: the caller owns the wall-clock limit (kill the worker) and knows which languages it can run.
Messages are multi-line plain text sized for a phone, for example:

```
assert keep_first_seen([3, 1, 3, 2, 1]) == [3, 1, 2]
  got:      [1, 2, 3]
  expected: [3, 1, 2]
```

`stdout` is capped at 64,000 characters.
Each test has its own 5 second timeout for async work that never settles; a synchronous infinite loop can only be stopped by the caller terminating the worker.

## Python: `py_harness.py`

Pure stdlib, targets Python 3.12 syntax (Pyodide).
Importing it also registers a `phone_ide` module in `sys.modules`, so learner code can write `from phone_ide import fetch_json` with no extra file.

Async entry points, for Pyodide (await them) and CPython (wrap in `asyncio.run`):

```python
async def check(solution_src: str, tests_src: str, *, test_timeout: float = 5.0) -> dict   # CheckResult
async def run(solution_src: str) -> dict                                                    # {"stdout": str, "error"?: str}
async def check_json(solution_src: str, tests_src: str) -> str                              # json.dumps(check(...))
async def run_json(solution_src: str) -> str                                                # json.dumps(run(...))
```

Sync wrappers for CPython only (they call `asyncio.run`, which Pyodide cannot use): `run_checks(solution_src, tests_src)` and `run_main(solution_src)`.

What `check` does:

1. Compiles and execs the learner source as a fresh module named `solution` (filename `solution.py`), registered in `sys.modules` for the duration of the check, then restored.
2. Builds the test namespace with `from solution import *` semantics (honors `__all__`, else every name not starting with `_`).
3. Rewrites bare `assert` statements in the tests so a failure reports the compared values (`got` / `expected` for `==`, `left` / `right` for other single comparisons, `value` for a plain non-bool expression). An assert with its own message keeps that message.
4. Runs every top-level `test_*` function defined in the tests, in definition order, awaiting the async ones. The display name is the first docstring line, else the function name.
5. Captures `print` output via `contextlib.redirect_stdout`.

Errors in learner code are reported on one line with the location, for example `ZeroDivisionError: division by zero (solution.py line 5)`.
`run` calls `main()` if the module defines it, sync or async, and reports a traceback trimmed to learner frames.

Suggested Pyodide wiring (once per worker):

```js
pyodide.FS.writeFile("/home/pyodide/py_harness.py", harnessSource)
pyodide.runPython("import sys; sys.path.insert(0, '/home/pyodide'); import py_harness")
const check = pyodide.globals.get("py_harness").check_json   // or pyodide.pyimport("py_harness")
const result = JSON.parse(await check(code, tests))
```

`phone_ide.fetch_json(url, *, method="GET", headers=None, body=None)` is async and returns the parsed JSON.
`body`, when given, is sent as JSON.
It raises `phone_ide.FetchError` (with `.status`) on a non-2xx status.
Under Pyodide it uses `pyodide.http.pyfetch`; on CPython it uses `urllib` in an executor thread.

## JavaScript: `js_harness.js`

Plain ES module.

```ts
export function checkJs(opts: { code: string; tests: string; testTimeoutMs?: number }): Promise<CheckResult>
export function runJs(opts: { code: string }): Promise<{ stdout: string; error?: string }>
export function prepareSource(code: string): string
```

How code and tests share scope: the learner code and the tests are concatenated, in that order, into the body of one `AsyncFunction` in strict mode, with `test`, `expect`, and `console` as its parameters.
The learner's top-level declarations become locals that the tests can see, and top-level `await` works.
`console` is a capturing object passed in, so the global console is never touched; `log`, `info`, `debug`, `table`, and `dir` write plain lines, `warn` and `error` are prefixed with `warn: ` and `error: `.

`prepareSource` handles module syntax line by line, on the leading keyword only:

- `export` and `export default` in front of `function`, `async function`, `class`, `const`, `let`, `var` are removed.
- A whole-line `export { a, b }` is removed (the names are already declared).
- `import` statements are not supported. A line starting with `import` (other than dynamic `import(`) makes the check return `status: "error"` with "imports are not available here". Exercises are self-contained by rule.

Learner code is compiled on its own first, so a syntax error is reported as "Your code did not load" rather than blamed on the tests.

`test(name, fn)` registers; tests run in registration order after the body finishes; `fn` may be async.
`expect(value)` supports `toBe` (Object.is), `toEqual` (deep; properties holding `undefined` are ignored, like Jest), `toBeTruthy`, `toBeFalsy`, `toContain` (string or any iterable), `toHaveLength`, `toBeCloseTo(n, digits = 2)`, and `toThrow(expected?)`, each also under `.not`.
`toThrow` and `rejects.toThrow` accept nothing, a substring of the message, a RegExp, or an error class.
`await expect(promise).rejects.toThrow(expected?)` also accepts a function returning a promise.
A `rejects` assertion that the test forgot to `await` is still awaited before the test is scored.

`runJs` runs the code, then awaits `main()` if a top-level `main` function exists.

### TypeScript

The harness takes JavaScript only.
Strip types first with sucrase, exactly these options, on both the learner code and the tests:

```js
import { transform } from "sucrase"
const js = transform(source, { transforms: ["typescript"], disableESTransforms: true }).code
```

The Mac verifier uses sucrase 3.35.1 (pinned in `content/tools/package.json`); use the same version on device.
`disableESTransforms` keeps modern syntax as written, so the output differs from the input only where types were.
TypeScript is stripped, never type-checked.

## SQL: `sql_check.js`

Plain ES module.
It never creates a database itself; the caller passes `openDatabase`, which returns a new empty database (or a promise of one) with the sql.js shape:

```ts
interface Db { exec(sql: string): { columns: string[]; values: unknown[][] }[]; close?(): void }

export function checkSql(opts: { openDatabase: () => Db | Promise<Db>; setup: string | null; query: string; solution: string }): Promise<CheckResult>
export function runSql(opts: { openDatabase: () => Db | Promise<Db>; setup: string | null; query: string }): Promise<{ stdout: string; error?: string }>
export function hasTopLevelOrderBy(sql: string): boolean
export function formatTable(columns: string[], rows: unknown[][]): string
```

With sql.js: `const SQL = await initSqlJs({ locateFile: () => wasmUrl }); const openDatabase = () => new SQL.Database()`.
The Mac verifier uses sql.js 1.17.0; use the same version on device so the SQLite engine matches.

What `checkSql` does:

1. Runs `setup` then the solution on one fresh database, and `setup` then the learner query on another.
2. Uses the last result set of each (a query may contain several statements).
3. Returns three results: "Same number of columns", "Same number of rows", and either "Same rows in the same order" (when the solution's last statement has an `ORDER BY` outside any parentheses) or "Same rows (any order)" (compared as a multiset).
4. Compares values only, never column names, so aliases are free. Integers compare exactly; floats within a relative 1e-9.
5. Puts the learner's result as a text table in `stdout` (first 50 rows).

A learner query that fails is `status: "error"` with "Your query failed: ...".
A failing `setup` or solution is an authoring bug and reports "The exercise is broken: ...".

## Offline checks

Contract 3 says checks never touch the network.
The Mac runners enforce it: during a check, JavaScript `fetch` rejects and Python sockets refuse to connect, with "network is off during checks, pass a fake instead".
The device runner should do the same during `check` (replace `fetch` in the worker, and do not expose a real fetch to Python), and leave the network alone during `run`.
