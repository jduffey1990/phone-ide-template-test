# Authoring exercises

The exercises already in `content/exercises/` are the reference.
Read one in your language before writing your own.

## What makes a good one

- One exercise teaches exactly one idea, stated in one sentence in `idea`. If you need "and" to state it, it is two exercises.
- The prompt says what to do, not which method to use. Give a concrete input and output where that helps.
- The stub is small enough to finish on a phone. Most are a single function.
- The tests pin down the edge case that makes the idea matter. If a plausible wrong answer would still pass, add the test that catches it.
- The explanation leads with the mechanism and gives the rule of thumb last.
- The stub and the solution carry no comments and no docstrings. Everything the learner needs is in `prompt.md`. Verify fails on a comment in either file.
- No emojis and no em dash character anywhere. Pack fails on either.

## Folders

`content/catalog.json` defines your folders and tracks:

```json
{
  "categories": [
    { "id": "warmups", "title": "Warm-ups" },
    { "id": "problems", "title": "Problems", "multi": true }
  ],
  "tracks": [{ "id": "one-liners", "title": "One-liners" }]
}
```

- A category is a folder on the Home screen, listed under your repo's name, in this order.
- `"multi": true` makes it a folder of multi-language problems.
- Every other folder holds single-language exercises, and may mix languages.
- `tracks` are the chips inside a folder, in this order. Leave the key out when every folder is `multi`.
- Ids are lowercase letters, digits and single dashes.
- A folder with no exercises is not shown.

## A single-language exercise

```
content/exercises/<category>/<track>/<slug>/
  exercise.json     required
  prompt.md         required
  stub.<ext>        required
  solution.<ext>    required
  tests.<ext>       python, javascript, typescript
  setup.sql         sql only, required there
  explanation.md    recommended
```

`<ext>` is `py`, `js`, `ts`, `vue` or `sql`, matching `language`.
No other files.

`exercise.json`, every field present, no others:

```json
{
  "title": "Keep first seen",
  "language": "python",
  "collection": "Lists",
  "order": 10,
  "minutes": 2,
  "idea": "A dict remembers insertion order, so building one from a list drops repeats and keeps each item where it first appeared.",
  "origin": "authored",
  "source": null
}
```

- `language` is `python`, `typescript`, `javascript`, `sql` or `vue`.
- `collection` is a section header inside the folder. `order` sorts inside a collection: use steps of 10.
- `minutes` is an honest estimate on a phone keyboard.
- `origin` is `authored` and `source` is `null`.
- To set the order of collections, add `content/collections.json`: a map from `"category/track"` (or `"category"` for a `multi` folder) to collection names in order.

## A multi-language problem

One entry the learner can solve in Python, TypeScript or JavaScript, picked from a dropdown.

```
content/exercises/<multi category>/<slug>/
  exercise.json        required
  prompt.md            required, shared, language-neutral
  explanation.md       recommended, shared
  explanation.py.md    optional notes for one language (also .ts.md, .js.md)
  stub.py  solution.py  tests.py
  stub.ts  solution.ts  tests.ts
```

```json
{
  "title": "Two sum",
  "collection": "Arrays and hashing",
  "order": 10,
  "minutes": 8,
  "idea": "A map from each value already seen to its index finds the partner in one pass.",
  "variants": {
    "python": { "origin": "authored", "source": null },
    "typescript": { "origin": "authored", "source": null }
  },
  "formerly": []
}
```

- The JavaScript variant is the TypeScript one with its types removed, built by pack. Do not write it by hand unless the derived one would be wrong.
- Because of that, do not use an enum, a namespace or a constructor parameter property in TypeScript.
- The shared prompt names no function, since each language has its own name for it. Pack fails on a prompt that mentions a name a stub declares.
- Every variant solves the same task with the same test cases.
- `variants` lists exactly the languages that have code files on disk.

## Tests

### Python (`tests.py`)

```python
def test_first_seen_order():
    """Keeps the order items first appeared in"""
    assert keep_first_seen([3, 1, 3, 2, 1]) == [3, 1, 2]
```

- Tests run with `from solution import *` already done.
- Top-level `test_*` functions, sync or `async def`, run in file order. The first docstring line is what the learner sees.
- Write `assert actual == expected` in that order.

### JavaScript and TypeScript (`tests.js`, `tests.ts`)

```js
test("muted stays muted: 0 is a real volume", () => {
  expect(volume(0)).toBe(0)
})
```

- The learner's top-level declarations are in scope.
- Matchers: `toBe`, `toEqual`, `toBeTruthy`, `toBeFalsy`, `toContain`, `toHaveLength`, `toBeCloseTo`, `toThrow`, each also under `.not`, plus `await expect(promise).rejects.toThrow()`.
- TypeScript is stripped, not type-checked, so tests check behavior only.

### SQL

- `setup.sql` creates the tables and seed rows in SQLite dialect.
- There is no tests file. The learner's query and `solution.sql` each run on a fresh copy and the result rows are compared.
- Row order is compared only when the solution ends with a top-level `ORDER BY`.

### Vue

No automatic check. The app shows the answer for self-comparison.

## What the phone can and cannot do

Everything runs on the phone, so write for the device, not your computer.

Python runs on Pyodide (Python 3.12):

- Standard library only.
- No threads, no subprocesses, no sockets, no `signal`.
- No `asyncio.run`: define `async def main()` and the app awaits it. Async tests are awaited too.
- No real network, real clock or unseeded randomness in tests.

JavaScript and TypeScript run in a browser Web Worker:

- No `import` or `require`. Exercises are self-contained.
- No Node APIs (`process`, `fs`, `Buffer`). Browser globals like `fetch`, `URL` and `setTimeout` are fine.
- No real network in tests.

A check that runs longer than 10 seconds is stopped.

## Checking your work

```sh
python3 content/tools/pack.py          # validate and write content/exercises.json
python3 content/tools/verify.py        # every solution passes, every stub fails
python3 content/tools/verify.py warmups/one-liners    # only some of them
```

Commit `content/exercises.json` together with the exercises it was packed from.
The app reads only that file.

The app runs every solution against its own tests on the phone before showing an exercise.
One that does not pass is hidden and named on the repo's row in the app, so a green `verify.py` here is what gets your exercises shown.

Renaming a folder, a track or a slug changes the exercise ids, and learners' progress is stored by id.
For a multi-language problem, list the old id in `formerly` and the app carries the progress over.
