"""Verify exercises against the shared harness.

Usage: python3 content/tools/verify.py [path-prefix ...] [--timeout SECONDS] [--jobs N]

  path-prefix   limit to exercises whose id starts with it, for example
                `python/async` or `content/exercises/python/async/` (either form works)

A multi-language problem (dsa, http) is verified once per language variant, shown as
`dsa/two-sum@python`. A derived JavaScript variant is verified like any other.

For each exercise or variant with tests, and each SQL exercise with a solution:
  - the solution must pass every check
  - the stub must fail at least one check (or error, or time out)
Each run is its own subprocess with a hard timeout, so an infinite loop cannot hang the verifier.
Also validates every selected exercise against Contract 1, lints for device constraints, and
fails any stub or solution that carries a comment or docstring.
Prints one line per exercise, then a summary. Exits non-zero on any failure.
"""

import argparse
import ast
import io
import json
import os
import re
import subprocess
import sys
import time
import tokenize
from concurrent.futures import ThreadPoolExecutor

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS_DIR)

import pack  # noqa: E402

SENTINEL = "@@PHONE_IDE_RESULT@@"
RUN_PY = os.path.join(TOOLS_DIR, "run_py.py")
RUN_JS = os.path.join(TOOLS_DIR, "run_js.mjs")
FIND_COMMENTS = os.path.join(TOOLS_DIR, "find_comments.mjs")

# Device constraints (Pyodide and a browser Web Worker) that CPython and Node would not catch.
PY_FORBIDDEN_MODULES = {"threading", "subprocess", "multiprocessing", "socket", "concurrent", "ctypes", "signal"}
JS_FORBIDDEN = [
    (re.compile(r"\brequire\s*\("), "require() is Node only"),
    (re.compile(r"\bprocess\."), "process is Node only"),
    (re.compile(r"""["']node:"""), "node: modules are Node only"),
    (re.compile(r"^\s*import\s*[\w{*\"']", re.M), "exercises do not use imports"),
]


# ---------------------------------------------------------------------------
# Lint
# ---------------------------------------------------------------------------


def lint_python(name, src):
    problems = []
    tree = ast.parse(src)
    for node in ast.walk(tree):
        mods = []
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods = [node.module]
        for m in mods:
            if m.split(".")[0] in PY_FORBIDDEN_MODULES:
                problems.append(f"{name}: imports {m}, not available on the device")
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "run"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "asyncio"
        ):
            problems.append(f"{name}: asyncio.run() does not work under Pyodide, define async def main instead")
    return problems


def lint_js(name, src):
    return [f"{name}: {why}" for rx, why in JS_FORBIDDEN if rx.search(src)]


NO_COMMENTS = "the learner's code carries no comments: say it in prompt.md (or explanation.md for a solution)"
VUE_SCRIPT_RE = re.compile(r"<script\b[^>]*>(.*?)</script>", re.S)


def python_comment_line(src):
    """Line of the first comment or docstring, or None."""
    lines = [t.start[0] for t in tokenize.generate_tokens(io.StringIO(src).readline) if t.type == tokenize.COMMENT]
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                lines.append(first.lineno)
    return min(lines, default=None)


SQL_STRING_OR_COMMENT_RE = re.compile(r"'(?:[^']|'')*'|\"[^\"]*\"|(--|/\*)")


def sql_comment_line(src):
    """Line of the first -- or /* comment outside a quoted string or identifier, or None."""
    for m in SQL_STRING_OR_COMMENT_RE.finditer(src):
        if m.group(1):
            return src[: m.start()].count("\n") + 1
    return None


def comment_sources(variant):
    """(name, language, source, first line of source in the file) for each piece of learner code to scan."""
    lang = variant["language"]
    ext = pack.EXT[lang]
    for key in ("stub", "solution"):
        src = variant[key]
        if src is None:
            continue
        if lang == "vue":
            for m in VUE_SCRIPT_RE.finditer(src):
                yield f"{key}.{ext}", "javascript", m.group(1), src[: m.start(1)].count("\n")
        else:
            yield f"{key}.{ext}", lang, src, 0


def find_js_comments(units):
    """One node call for every JavaScript and TypeScript source: {(unit id, name): line}."""
    items = {}
    for unit_id, _ex, variant in units:
        for name, lang, src, offset in comment_sources(variant):
            if lang in ("javascript", "typescript"):
                items[json.dumps([unit_id, name, offset])] = {"source": src, "typescript": lang == "typescript"}
    if not items:
        return {}
    proc = subprocess.run(["node", FIND_COMMENTS], input=json.dumps(items), capture_output=True, text=True, cwd=TOOLS_DIR)
    if proc.returncode != 0:
        raise pack.ContentError("find_comments.mjs failed: " + (proc.stderr.strip().splitlines() or ["no output"])[-1])
    found = {}
    for key, line in json.loads(proc.stdout).items():
        unit_id, name, offset = json.loads(key)
        if line is not None:
            found.setdefault((unit_id, name), line + offset)
    return found


def lint_comments(unit_id, variant, js_comments):
    problems = []
    for name, lang, src, _offset in comment_sources(variant):
        line = None
        if lang == "python":
            line = python_comment_line(src)
        elif lang == "sql":
            line = sql_comment_line(src)
        else:
            line = js_comments.get((unit_id, name))
        if line is not None:
            problems.append(f"{name}: comment on line {line}, {NO_COMMENTS}")
    if variant["language"] == "vue":
        for key in ("stub", "solution"):
            src = variant[key] or ""
            if "<!--" in src:
                line = src[: src.index("<!--")].count("\n") + 1
                problems.append(f"{key}.vue: comment on line {line}, {NO_COMMENTS}")
    return problems


def lint(unit_id, variant, js_comments):
    lang = variant["language"]
    ext = pack.EXT[lang]
    problems = []
    for key in ("stub", "solution", "tests"):
        src = variant[key]
        if src is None:
            continue
        name = f"{key}.{ext}"
        if lang == "python":
            problems += lint_python(name, src)
        elif lang in ("javascript", "typescript"):
            problems += lint_js(name, src)
    return problems + lint_comments(unit_id, variant, js_comments)


# ---------------------------------------------------------------------------
# Running one job in a subprocess
# ---------------------------------------------------------------------------


def _device_like_python():
    """Pick an interpreter that behaves like the device's Python 3.12.

    Python 3.14 stopped evaluating annotations at definition time, so a
    missing import behind a type hint passes there and fails on the device.
    Prefer 3.12, then the nearest older-behaving versions.
    """
    import shutil

    for name in ("python3.12", "python3.13", "python3.11"):
        found = shutil.which(name)
        if found:
            return found
    return sys.executable


DEVICE_LIKE_PYTHON = _device_like_python()


def run_job(job, timeout):
    if job["kind"] == "python":
        cmd = [DEVICE_LIKE_PYTHON, "-I", RUN_PY]
    else:
        cmd = ["node", RUN_JS]
    try:
        proc = subprocess.run(
            cmd,
            input=json.dumps(job),
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=TOOLS_DIR,
        )
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "results": [], "stdout": "", "error": f"timed out after {timeout:g}s"}
    out = proc.stdout
    if SENTINEL not in out:
        tail = (proc.stderr or out).strip().splitlines()[-3:]
        return {"status": "error", "results": [], "stdout": "", "error": "runner died: " + " | ".join(tail)}
    return json.loads(out.rsplit(SENTINEL, 1)[1])


def check_job(ex, variant, code_key):
    return {
        "kind": variant["language"],
        "mode": "check",
        "code": variant[code_key],
        "tests": variant["tests"],
        "setup": ex["setup"],
        "solution": variant["solution"],
    }


def summarize(result):
    """(passed, total, first_failure_text)."""
    results = result.get("results", [])
    passed = sum(1 for r in results if r["passed"])
    first = None
    if result["status"] != "done":
        first = f"{result['status']}: {result.get('error', '')}"
    else:
        for r in results:
            if not r["passed"]:
                first = f"{r['name']}: {r.get('message', '')}"
                break
    return passed, len(results), first


def entry_id(entry):
    category, track, slug, _ = entry
    return f"{category}/{slug}" if track is None else f"{category}/{track}/{slug}"


def load_units(entries):
    """(units, failures). A unit is (display id, exercise, variant); a failure is (id, message)."""
    loaded, failures = [], []
    for entry in entries:
        try:
            loaded.append(pack.load_exercise(*entry))
        except pack.ContentError as e:
            failures.append((entry_id(entry), str(e)))
    pack.derive_javascript(loaded)
    units = []
    for ex in loaded:
        multi = ex["category"] in pack.MULTI_CATEGORIES
        for variant in ex["variants"]:
            units.append((f'{ex["id"]}@{variant["language"]}' if multi else ex["id"], ex, variant))
    return units, failures


def verify_one(unit, timeout, js_comments):
    """Returns (verdict, id, detail). verdict is ok, FAIL, or skip."""
    unit_id, ex, variant = unit
    problems = lint(unit_id, variant, js_comments)
    if problems:
        return "FAIL", unit_id, "; ".join(problems)

    is_sql = variant["language"] == "sql"
    if not is_sql and variant["tests"] is None:
        return "skip", unit_id, "no tests"
    if variant["solution"] is None:
        if is_sql:
            return "skip", unit_id, "imported, no solution to compare against"
        return "FAIL", unit_id, "has tests but no solution, so the tests cannot be verified"

    sol = run_job(check_job(ex, variant, "solution"), timeout)
    s_pass, s_total, s_first = summarize(sol)
    if sol["status"] != "done" or s_pass != s_total or s_total == 0:
        detail = s_first or "no checks ran"
        return "FAIL", unit_id, f"solution: {detail}"

    stub = run_job(check_job(ex, variant, "stub"), timeout)
    t_pass, t_total, _ = summarize(stub)
    if stub["status"] == "done" and t_pass == t_total:
        return "FAIL", unit_id, f"stub passes all {t_total} checks, it must fail at least one"
    stub_note = f"stub {stub['status']}" if stub["status"] != "done" else f"stub fails {t_total - t_pass}/{t_total}"
    note = " (derived)" if variant["derived"] else ""
    return "ok", unit_id, f"solution {s_pass}/{s_total}, {stub_note}{note}"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def normalize_prefix(p):
    full = os.path.abspath(p)
    if os.path.exists(full) and full.startswith(pack.EXERCISES_DIR):
        p = os.path.relpath(full, pack.EXERCISES_DIR)
        return "" if p == "." else p.replace(os.sep, "/")
    for lead in ("content/exercises/", "exercises/"):
        if p.startswith(lead):
            p = p[len(lead) :]
    return p.strip("/")


def main(argv):
    ap = argparse.ArgumentParser(description="Verify exercises against the shared harness.")
    ap.add_argument("prefixes", nargs="*", help="exercise id or path prefixes to verify (default: all)")
    ap.add_argument("--timeout", type=float, default=10.0, help="seconds per solution or stub run (default 10)")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4, help="parallel exercises")
    args = ap.parse_args(argv[1:])

    prefixes = [normalize_prefix(p) for p in args.prefixes]
    started = time.monotonic()
    try:
        entries = list(pack.iter_exercise_dirs())
    except pack.ContentError as e:
        print(f"FAIL  {e}")
        return 1
    if prefixes:
        entries = [e for e in entries if any(entry_id(e).startswith(p) for p in prefixes)]
    entries.sort(key=lambda e: (pack.CATEGORY_IDS.index(e[0]), -1 if e[1] is None else pack.TRACK_IDS.index(e[1]), e[2]))
    if not entries:
        print("verify: no exercises matched")
        return 1

    counts = {"ok": 0, "FAIL": 0, "skip": 0}
    try:
        units, load_failures = load_units(entries)
        js_comments = find_js_comments(units)
    except pack.ContentError as e:
        print(f"FAIL  {e}")
        return 1
    width = max(len(i) for i, *_ in units + load_failures)
    for unit_id, message in load_failures:
        counts["FAIL"] += 1
        print(f"{'FAIL':<5} {unit_id:<{width}}  {message}", flush=True)
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        futures = [pool.submit(verify_one, u, args.timeout, js_comments) for u in units]
        for fut in futures:
            verdict, ex_id, detail = fut.result()
            counts[verdict] += 1
            detail = " / ".join(line.strip() for line in detail.splitlines() if line.strip())
            print(f"{verdict:<5} {ex_id:<{width}}  {detail}", flush=True)

    elapsed = time.monotonic() - started
    print(f"verify: {counts['ok']} ok, {counts['FAIL']} failed, {counts['skip']} skipped in {elapsed:.1f}s")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
