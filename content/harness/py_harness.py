"""Phone IDE check harness for Python.

One file, pure stdlib, shared by the Mac verifier (CPython) and the device runner (Pyodide).

Async entry points (await these; they work under Pyodide's event loop and under asyncio.run):
    check(solution_src, tests_src) -> dict      CheckResult
    run(solution_src) -> dict                   {"stdout", "error"?}
    check_json(...) / run_json(...) -> str      the same, serialized, for easy hand-off to JS

Sync wrappers for CPython only (they call asyncio.run, which Pyodide cannot use):
    run_checks(solution_src, tests_src) -> dict
    run_main(solution_src) -> dict

Importing this file also registers a `phone_ide` module with `fetch_json` for learner code.
"""

import ast
import asyncio
import contextlib
import inspect
import io
import json
import linecache
import sys
import traceback
import types

SOLUTION_FILE = "solution.py"
TESTS_FILE = "tests.py"
TEST_TIMEOUT_SECONDS = 5.0
MAX_STDOUT_CHARS = 64_000
MAX_REPR_CHARS = 300

_IN_PYODIDE = "pyodide" in sys.modules or sys.platform == "emscripten"


# ---------------------------------------------------------------------------
# phone_ide.fetch_json: real HTTP for the Run action
# ---------------------------------------------------------------------------


class FetchError(Exception):
    """Raised by fetch_json when the server answers with a non-2xx status."""

    def __init__(self, status, url, body=""):
        super().__init__(f"HTTP {status} for {url}")
        self.status = status
        self.url = url
        self.body = body


async def fetch_json(url, *, method="GET", headers=None, body=None):
    """Fetch `url` and return the parsed JSON body.

    `body`, when given, is sent as JSON with a Content-Type header.
    Raises FetchError on a non-2xx status.
    Uses pyodide.http.pyfetch under Pyodide and urllib in a worker thread on CPython.
    """
    headers = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body)
        headers.setdefault("Content-Type", "application/json")

    if _IN_PYODIDE:
        from pyodide.http import pyfetch  # type: ignore[import-not-found]

        kwargs = {"method": method, "headers": headers}
        if data is not None:
            kwargs["body"] = data
        resp = await pyfetch(url, **kwargs)
        if not resp.ok:
            raise FetchError(resp.status, url, await resp.string())
        return await resp.json()

    import urllib.error
    import urllib.request

    def blocking():
        req = urllib.request.Request(
            url,
            data=None if data is None else data.encode(),
            headers={"User-Agent": "phone-ide", **headers},
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            raise FetchError(e.code, url, e.read().decode(errors="replace")) from None

    return await asyncio.get_running_loop().run_in_executor(None, blocking)


def _install_phone_ide_module():
    if "phone_ide" in sys.modules:
        return
    mod = types.ModuleType("phone_ide", "Helpers available to learner code in Phone IDE.")
    mod.fetch_json = fetch_json
    mod.FetchError = FetchError
    mod.__all__ = ["fetch_json", "FetchError"]
    sys.modules["phone_ide"] = mod


_install_phone_ide_module()


# ---------------------------------------------------------------------------
# Assertion rewriting: `assert got == want` reports both values
# ---------------------------------------------------------------------------

_OP_TEXT = {
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.In: "in",
    ast.NotIn: "not in",
    ast.Is: "is",
    ast.IsNot: "is not",
}


def _short_repr(value):
    try:
        text = repr(value)
    except Exception as e:  # a broken __repr__ must not break the report
        text = f"<unprintable {type(value).__name__}: {e}>"
    if len(text) > MAX_REPR_CHARS:
        text = text[: MAX_REPR_CHARS - 3] + "..."
    return text


def _cmp_message(text, op, left, right):
    if op == "==":
        return f"assert {text}\n  got:      {_short_repr(left)}\n  expected: {_short_repr(right)}"
    return f"assert {text}\n  left:  {_short_repr(left)}\n  right: {_short_repr(right)}"


def _plain_message(text, value):
    if isinstance(value, bool) or value is None:
        return f"assert {text}"
    return f"assert {text}\n  value: {_short_repr(value)}"


class _AssertRewriter(ast.NodeTransformer):
    """Rewrites asserts without a message so a failure carries the compared values.

    `assert a == b` becomes `assert (_pi_l := a) == (_pi_r := b), _pi_cmp(text, "==", _pi_l, _pi_r)`.
    The message expression only runs when the assert fails, and each side is evaluated once.
    """

    def __init__(self, source):
        self.source = source

    def visit_Assert(self, node):
        if node.msg is not None:
            return node
        test = node.test
        text = ast.get_source_segment(self.source, test) or "<expression>"
        text = " ".join(text.split())
        if isinstance(test, ast.Compare) and len(test.ops) == 1 and type(test.ops[0]) in _OP_TEXT:
            left = ast.NamedExpr(target=ast.Name("_pi_l", ast.Store()), value=test.left)
            right = ast.NamedExpr(target=ast.Name("_pi_r", ast.Store()), value=test.comparators[0])
            new_test = ast.Compare(left=left, ops=test.ops, comparators=[right])
            msg = ast.Call(
                func=ast.Name("_pi_cmp", ast.Load()),
                args=[
                    ast.Constant(text),
                    ast.Constant(_OP_TEXT[type(test.ops[0])]),
                    ast.Name("_pi_l", ast.Load()),
                    ast.Name("_pi_r", ast.Load()),
                ],
                keywords=[],
            )
        else:
            new_test = ast.NamedExpr(target=ast.Name("_pi_v", ast.Store()), value=test)
            msg = ast.Call(
                func=ast.Name("_pi_plain", ast.Load()),
                args=[ast.Constant(text), ast.Name("_pi_v", ast.Load())],
                keywords=[],
            )
        new = ast.Assert(test=new_test, msg=msg)
        return ast.copy_location(new, node)


def _compile_tests(source):
    tree = ast.parse(source, TESTS_FILE)
    tree = _AssertRewriter(source).visit(tree)
    ast.fix_missing_locations(tree)
    return compile(tree, TESTS_FILE, "exec", optimize=0, dont_inherit=True)


# ---------------------------------------------------------------------------
# Error formatting, phone sized
# ---------------------------------------------------------------------------


def _register_source(filename, source):
    lines = source.splitlines(keepends=True)
    linecache.cache[filename] = (len(source), None, lines, filename)


def _user_frames(tb):
    return [f for f in traceback.extract_tb(tb) if f.filename in (SOLUTION_FILE, TESTS_FILE)]


def _one_line_error(exc):
    """`ValueError: bad input (solution.py line 4)` style, pointing at the deepest user frame."""
    if isinstance(exc, SyntaxError):
        where = f" ({exc.filename} line {exc.lineno})" if exc.lineno else ""
        return f"{type(exc).__name__}: {exc.msg}{where}"
    head = "".join(traceback.format_exception_only(type(exc), exc)).strip()
    frames = _user_frames(exc.__traceback__)
    if frames:
        f = frames[-1]
        head += f" ({f.filename} line {f.lineno})"
    return head


def _short_traceback(exc):
    """A traceback trimmed to learner frames, for the Run action."""
    if isinstance(exc, SyntaxError):
        return _one_line_error(exc)
    lines = []
    for f in _user_frames(exc.__traceback__):
        lines.append(f"  {f.filename} line {f.lineno}, in {f.name}")
        if f.line:
            lines.append(f"    {f.line.strip()}")
    lines.append("".join(traceback.format_exception_only(type(exc), exc)).strip())
    return "\n".join(lines)


class _BoundedStdout(io.StringIO):
    def write(self, s):
        room = MAX_STDOUT_CHARS - self.tell()
        if room > 0:
            super().write(s[:room])
        return len(s)


# ---------------------------------------------------------------------------
# Loading learner code
# ---------------------------------------------------------------------------


def _load_solution(source):
    """Exec learner source as a fresh module named `solution` and register it in sys.modules."""
    _register_source(SOLUTION_FILE, source)
    code = compile(source, SOLUTION_FILE, "exec", optimize=0, dont_inherit=True)
    module = types.ModuleType("solution")
    module.__file__ = SOLUTION_FILE
    sys.modules["solution"] = module
    exec(code, module.__dict__)
    return module


def _star_names(module):
    names = getattr(module, "__all__", None)
    if names is None:
        names = [n for n in module.__dict__ if not n.startswith("_")]
    return {n: module.__dict__[n] for n in names}


def _display_name(name, fn):
    doc = inspect.getdoc(fn)
    if doc:
        first = doc.strip().splitlines()[0].strip()
        if first:
            return first
    return name


async def _call_maybe_async(fn, timeout):
    result = fn()
    if inspect.isawaitable(result):
        result = await asyncio.wait_for(result, timeout)
    return result


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------


async def check(solution_src, tests_src, *, test_timeout=TEST_TIMEOUT_SECONDS):
    """Load the learner's code, run every `test_*` in tests_src, return a CheckResult dict."""
    out = _BoundedStdout()
    results = []
    previous = sys.modules.get("solution")
    try:
        with contextlib.redirect_stdout(out):
            try:
                module = _load_solution(solution_src)
            except BaseException as e:  # noqa: BLE001 - learner code may raise anything
                if isinstance(e, KeyboardInterrupt):
                    raise
                return _result("error", [], out, f"Your code did not load: {_one_line_error(e)}")

            try:
                _register_source(TESTS_FILE, tests_src)
                code = _compile_tests(tests_src)
                namespace = {"__name__": "tests", "__file__": TESTS_FILE}
                namespace.update(_star_names(module))
                namespace.update(_pi_cmp=_cmp_message, _pi_plain=_plain_message)
                exec(code, namespace)
            except BaseException as e:  # noqa: BLE001
                if isinstance(e, KeyboardInterrupt):
                    raise
                return _result("error", [], out, f"The tests did not load: {_one_line_error(e)}")

            tests = [
                (name, fn)
                for name, fn in namespace.items()
                if name.startswith("test_")
                and inspect.isfunction(fn)
                and fn.__code__.co_filename == TESTS_FILE
            ]
            if not tests:
                return _result("error", [], out, "No test_ functions found in the tests.")

            for name, fn in tests:
                display = _display_name(name, fn)
                try:
                    await _call_maybe_async(fn, test_timeout)
                    results.append({"name": display, "passed": True})
                except AssertionError as e:
                    msg = str(e) or _assert_fallback(e)
                    results.append({"name": display, "passed": False, "message": msg})
                except (asyncio.TimeoutError, TimeoutError):
                    results.append(
                        {"name": display, "passed": False, "message": f"Timed out after {test_timeout:g}s"}
                    )
                except BaseException as e:  # noqa: BLE001
                    if isinstance(e, KeyboardInterrupt):
                        raise
                    results.append({"name": display, "passed": False, "message": _one_line_error(e)})
        return _result("done", results, out)
    finally:
        if previous is None:
            sys.modules.pop("solution", None)
        else:
            sys.modules["solution"] = previous


def _assert_fallback(exc):
    frames = _user_frames(exc.__traceback__)
    if frames and frames[-1].line:
        return f"{frames[-1].line.strip()} (line {frames[-1].lineno})"
    return "Assertion failed"


async def run(solution_src):
    """The Run action: exec the learner's code, call `main()` if defined (sync or async)."""
    out = _BoundedStdout()
    previous = sys.modules.get("solution")
    error = None
    try:
        with contextlib.redirect_stdout(out):
            try:
                module = _load_solution(solution_src)
                main = module.__dict__.get("main")
                if callable(main):
                    result = main()
                    if inspect.isawaitable(result):
                        await result
            except BaseException as e:  # noqa: BLE001
                if isinstance(e, KeyboardInterrupt):
                    raise
                if isinstance(e, SystemExit) and e.code in (None, 0):
                    pass
                else:
                    error = _short_traceback(e)
    finally:
        if previous is None:
            sys.modules.pop("solution", None)
        else:
            sys.modules["solution"] = previous
    result = {"stdout": out.getvalue()}
    if error:
        result["error"] = error
    return result


def _result(status, results, out, error=None):
    result = {"status": status, "results": results, "stdout": out.getvalue()}
    if error:
        result["error"] = error
    return result


async def check_json(solution_src, tests_src):
    return json.dumps(await check(solution_src, tests_src))


async def run_json(solution_src):
    return json.dumps(await run(solution_src))


def run_checks(solution_src, tests_src):
    """CPython only: synchronous wrapper around check()."""
    return asyncio.run(check(solution_src, tests_src))


def run_main(solution_src):
    """CPython only: synchronous wrapper around run()."""
    return asyncio.run(run(solution_src))
