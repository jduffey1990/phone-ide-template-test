# Phone IDE problem set template

Write your own coding exercises and practise them in the Phone IDE app on your iPhone.
Fork this repo, add exercises, and connect your fork in the app.
Nothing is hosted for you and nothing needs a server: the app reads one file from your public repo.

## How it works

1. Fork this repo. The fork has to be public.
2. Add or change exercises under `content/exercises/`. `content/AUTHORING.md` explains the format.
3. Pack and verify:

   ```sh
   cd content/tools && npm install && cd ../..
   python3 content/tools/pack.py
   python3 content/tools/verify.py
   ```

4. Commit your exercises together with `content/exercises.json`, and push.
5. In the app: Home, Your repos, then enter `your-name/your-fork`.

Your folders appear on the Home screen under your repo's name.
The app picks up later pushes when it starts, or from Sync now on the repo's row.
Connecting a repo is a one-time purchase in the app.

## What the app can run

Python 3.12 (standard library only), TypeScript, JavaScript and SQL (SQLite) are checked automatically.
Vue is shown for self-comparison.
The language runtimes ship inside the app, so a repo cannot add a language.

## What checks your exercises

Three things, in the order you meet them.

- `verify.py` on your machine: every solution must pass its tests and every stub must fail at least one.
- The workflow in `.github/workflows/content.yml` on every push. It runs the official tools from this template repo, not the copies in your fork.
- The app itself. Before it shows anything from a repo, it runs every exercise's own solution against its own tests on the phone. An exercise whose solution does not pass is hidden and named on the repo's row.

The last one cannot be switched off from a repo, so an exercise that reaches a learner is one that can be solved.

## Requirements

Python 3.12 or 3.13 and Node 20 or later, for the tools.
The exercises themselves need nothing but the app.

## License

MIT. See `LICENSE`.
