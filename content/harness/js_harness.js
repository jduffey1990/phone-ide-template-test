// Phone IDE check harness for JavaScript.
//
// Plain ES module, no dependencies, no Node-only APIs: it runs unchanged in a browser
// Web Worker and in Node. The caller passes JavaScript; TypeScript must already be
// stripped (see README.md for the exact transform).
//
// Exports:
//   checkJs({ code, tests, testTimeoutMs? }) -> Promise<CheckResult>
//   runJs({ code })                          -> Promise<{ stdout, error? }>
//   prepareSource(code)                      -> string   (export neutralizing, exposed for tests)

const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;

export const TEST_TIMEOUT_MS = 5000;
const MAX_STDOUT_CHARS = 64000;
const MAX_FORMAT_CHARS = 300;

// ---------------------------------------------------------------------------
// Source preparation
// ---------------------------------------------------------------------------

class ImportNotSupported extends Error {}

/**
 * Makes learner code runnable as the body of one async function, so its top-level
 * declarations are plain locals that the tests (appended after it) can see.
 *
 * - `export function f`, `export const x`, `export class C`, `export async function`,
 *   `export default function f` lose the `export` / `export default` prefix.
 * - `export { a, b }` lists are removed (the names are already declared).
 * - `import` statements are not supported: exercises are self-contained.
 *   A line starting with `import ` (other than `import(`) raises ImportNotSupported.
 * This works line by line on the leading keyword, so it never rewrites text in the
 * middle of a line; a template literal line that starts with `export ` would be
 * changed, which exercises avoid.
 */
export function prepareSource(code) {
  const lines = code.split("\n");
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (/^\s*import\s*[\w{*"']/.test(line) && !/^\s*import\s*\(/.test(line)) {
      throw new ImportNotSupported(
        `line ${i + 1}: imports are not available here, everything you need is already in scope`,
      );
    }
    if (/^\s*export\s*\{[^}]*\}\s*;?\s*$/.test(line)) {
      lines[i] = "";
      continue;
    }
    lines[i] = line.replace(/^(\s*)export\s+(default\s+)?(?=(async\s+)?function\b|class\b|const\b|let\b|var\b)/, "$1");
  }
  return lines.join("\n");
}

// ---------------------------------------------------------------------------
// Value formatting and deep equality
// ---------------------------------------------------------------------------

export function format(value, seen = new Set()) {
  const text = formatInner(value, seen);
  return text.length > MAX_FORMAT_CHARS ? text.slice(0, MAX_FORMAT_CHARS - 3) + "..." : text;
}

function formatInner(value, seen) {
  if (typeof value === "string") return JSON.stringify(value);
  if (typeof value === "bigint") return `${value}n`;
  if (typeof value === "function") return `[Function ${value.name || "anonymous"}]`;
  if (typeof value === "symbol") return value.toString();
  if (value === null || typeof value !== "object") return String(value);
  if (seen.has(value)) return "[Circular]";
  seen.add(value);
  try {
    if (value instanceof Error) return `${value.name}: ${value.message}`;
    if (value instanceof Date) return `Date(${isNaN(value) ? "Invalid" : value.toISOString()})`;
    if (value instanceof RegExp) return String(value);
    if (Array.isArray(value)) return `[${value.map((v) => formatInner(v, seen)).join(", ")}]`;
    if (value instanceof Map) {
      const body = [...value].map(([k, v]) => `${formatInner(k, seen)} => ${formatInner(v, seen)}`);
      return `Map {${body.join(", ")}}`;
    }
    if (value instanceof Set) return `Set {${[...value].map((v) => formatInner(v, seen)).join(", ")}}`;
    if (typeof value.then === "function") return "Promise {}";
    const keys = Object.keys(value);
    const body = keys.map((k) => `${/^[A-Za-z_$][\w$]*$/.test(k) ? k : JSON.stringify(k)}: ${formatInner(value[k], seen)}`);
    const proto = Object.getPrototypeOf(value);
    const name = proto && proto !== Object.prototype && proto.constructor ? proto.constructor.name + " " : "";
    return `${name}{${body.length ? " " + body.join(", ") + " " : ""}}`;
  } finally {
    seen.delete(value);
  }
}

/** Deep equality in the spirit of Jest's toEqual: properties holding undefined are ignored. */
export function deepEqual(a, b, seen = new Map()) {
  if (Object.is(a, b)) return true;
  if (typeof a !== "object" || typeof b !== "object" || a === null || b === null) return false;
  if (seen.get(a) === b) return true;
  seen.set(a, b);
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  if (a instanceof Date || b instanceof Date) {
    return a instanceof Date && b instanceof Date && Object.is(a.getTime(), b.getTime());
  }
  if (a instanceof RegExp || b instanceof RegExp) return String(a) === String(b);
  if (a instanceof Map || b instanceof Map) {
    if (!(a instanceof Map && b instanceof Map) || a.size !== b.size) return false;
    for (const [k, v] of a) if (!b.has(k) || !deepEqual(v, b.get(k), seen)) return false;
    return true;
  }
  if (a instanceof Set || b instanceof Set) {
    if (!(a instanceof Set && b instanceof Set) || a.size !== b.size) return false;
    outer: for (const x of a) {
      if (b.has(x)) continue;
      for (const y of b) if (deepEqual(x, y, seen)) continue outer;
      return false;
    }
    return true;
  }
  if (Array.isArray(a)) {
    if (a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) if (!deepEqual(a[i], b[i], seen)) return false;
    return true;
  }
  const ka = Object.keys(a).filter((k) => a[k] !== undefined);
  const kb = Object.keys(b).filter((k) => b[k] !== undefined);
  if (ka.length !== kb.length) return false;
  for (const k of ka) {
    if (!Object.prototype.hasOwnProperty.call(b, k) || !deepEqual(a[k], b[k], seen)) return false;
  }
  return true;
}

// ---------------------------------------------------------------------------
// expect
// ---------------------------------------------------------------------------

class AssertionFailure extends Error {}

function errorMatches(err, expected) {
  if (expected === undefined) return true;
  const message = err && typeof err === "object" && "message" in err ? String(err.message) : String(err);
  if (typeof expected === "string") return message.includes(expected);
  if (expected instanceof RegExp) return expected.test(message);
  if (typeof expected === "function") return err instanceof expected;
  if (expected && typeof expected === "object" && "message" in expected) return message === expected.message;
  return false;
}

function describeExpected(expected) {
  if (expected === undefined) return "";
  if (typeof expected === "function") return ` ${expected.name}`;
  return ` matching ${format(expected)}`;
}

function makeMatchers(actual, negated) {
  const not = negated ? "not " : "";
  const assert = (ok, message) => {
    if (ok === negated) throw new AssertionFailure(message);
  };
  const gotExpected = (verb, expected) =>
    negated ? `expected ${format(actual)} not ${verb} ${format(expected)}` : `got:      ${format(actual)}\nexpected: ${format(expected)}`;

  return {
    toBe(expected) {
      assert(Object.is(actual, expected), gotExpected("to be", expected));
    },
    toEqual(expected) {
      assert(deepEqual(actual, expected), gotExpected("to equal", expected));
    },
    toBeTruthy() {
      assert(Boolean(actual), `expected ${format(actual)} ${not}to be truthy`);
    },
    toBeFalsy() {
      assert(!actual, `expected ${format(actual)} ${not}to be falsy`);
    },
    toContain(item) {
      const ok =
        typeof actual === "string"
          ? actual.includes(item)
          : actual != null && typeof actual[Symbol.iterator] === "function" && [...actual].includes(item);
      assert(ok, `expected ${format(actual)} ${not}to contain ${format(item)}`);
    },
    toHaveLength(length) {
      const has = actual != null ? actual.length : undefined;
      assert(has === length, `expected length ${not}${length}, got ${format(has)} for ${format(actual)}`);
    },
    toBeCloseTo(expected, digits = 2) {
      const ok = typeof actual === "number" && Math.abs(actual - expected) < Math.pow(10, -digits) / 2;
      assert(ok, `expected ${format(actual)} ${not}to be close to ${format(expected)} (${digits} digits)`);
    },
    toThrow(expected) {
      if (typeof actual !== "function") throw new AssertionFailure("toThrow needs a function: expect(() => f()).toThrow()");
      let threw = false;
      let error;
      try {
        actual();
      } catch (e) {
        threw = true;
        error = e;
      }
      const ok = threw && errorMatches(error, expected);
      const detail = threw ? `it threw ${format(error)}` : "it did not throw";
      assert(ok, `expected the function ${not}to throw${describeExpected(expected)}, ${detail}`);
    },
  };
}

function makeExpect(pending) {
  return function expect(actual) {
    const matchers = makeMatchers(actual, false);
    matchers.not = makeMatchers(actual, true);
    const rejects = {
      toThrow(expected) {
        const p = (async () => {
          let threw = false;
          let error;
          try {
            await (typeof actual === "function" ? actual() : actual);
          } catch (e) {
            threw = true;
            error = e;
          }
          if (!threw) throw new AssertionFailure(`expected the promise to reject${describeExpected(expected)}, it resolved`);
          if (!errorMatches(error, expected)) {
            throw new AssertionFailure(`expected the promise to reject${describeExpected(expected)}, it rejected with ${format(error)}`);
          }
        })();
        pending.push(p);
        return p;
      },
    };
    matchers.rejects = rejects;
    return matchers;
  };
}

// ---------------------------------------------------------------------------
// console capture
// ---------------------------------------------------------------------------

function makeConsole() {
  let text = "";
  const write = (prefix) => (...args) => {
    if (text.length >= MAX_STDOUT_CHARS) return;
    const line = args.map((a) => (typeof a === "string" ? a : format(a))).join(" ");
    text = (text + prefix + line + "\n").slice(0, MAX_STDOUT_CHARS);
  };
  const c = {
    log: write(""),
    info: write(""),
    debug: write(""),
    warn: write("warn: "),
    error: write("error: "),
    table: write(""),
    dir: write(""),
  };
  return { console: c, read: () => text };
}

// ---------------------------------------------------------------------------
// Running
// ---------------------------------------------------------------------------

function errorText(e) {
  if (e instanceof ImportNotSupported) return e.message;
  if (e instanceof Error) return `${e.name}: ${e.message}`;
  return `Thrown: ${format(e)}`;
}

function compile(body, params) {
  return new AsyncFunction(...params, '"use strict";\n' + body);
}

function withTimeout(promise, ms) {
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new AssertionFailure(`Timed out after ${ms / 1000}s`)), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}

const PARAMS = ["test", "expect", "console"];

/**
 * Runs learner JavaScript plus tests JavaScript and returns a CheckResult.
 * @param {{ code: string, tests: string, testTimeoutMs?: number }} opts
 */
export async function checkJs({ code, tests, testTimeoutMs = TEST_TIMEOUT_MS }) {
  const out = makeConsole();
  const done = (status, results, error) => {
    const r = { status, results, stdout: out.read() };
    if (error) r.error = error;
    return r;
  };

  let learner;
  try {
    learner = prepareSource(code);
    compile(learner, PARAMS);
  } catch (e) {
    return done("error", [], `Your code did not load: ${errorText(e)}`);
  }

  let fn;
  try {
    fn = compile(learner + "\n;\n" + prepareSource(tests), PARAMS);
  } catch (e) {
    return done("error", [], `The tests did not load: ${errorText(e)}`);
  }

  const registered = [];
  const test = (name, body) => registered.push({ name: String(name), body });
  let pending = [];
  const expect = makeExpect({ push: (p) => pending.push(p) });

  try {
    await fn(test, expect, out.console);
  } catch (e) {
    return done("error", [], `Your code did not load: ${errorText(e)}`);
  }
  if (registered.length === 0) return done("error", [], "No test(...) calls found in the tests.");

  const results = [];
  for (const { name, body } of registered) {
    pending = [];
    try {
      await withTimeout(
        (async () => {
          await body();
          // Catch `expect(p).rejects.toThrow()` written without `await`.
          await Promise.all(pending);
        })(),
        testTimeoutMs,
      );
      results.push({ name, passed: true });
    } catch (e) {
      const message = e instanceof AssertionFailure ? e.message : errorText(e);
      results.push({ name, passed: false, message });
    }
  }
  return done("done", results);
}

/**
 * The Run action: runs learner JavaScript, then awaits `main()` if it is defined.
 * @param {{ code: string }} opts
 */
export async function runJs({ code }) {
  const out = makeConsole();
  try {
    const body = prepareSource(code) + '\n;\nreturn typeof main === "function" ? main : undefined;';
    const main = await compile(body, ["console"])(out.console);
    if (main) await main();
    return { stdout: out.read() };
  } catch (e) {
    return { stdout: out.read(), error: errorText(e) };
  }
}
