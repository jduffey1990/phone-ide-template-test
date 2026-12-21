// Phone IDE check logic for SQL exercises.
//
// Plain ES module, no dependencies, environment neutral. It never opens a database
// itself: the caller passes `openDatabase`, which returns a fresh empty database
// (or a promise of one) with the sql.js shape:
//
//   db.exec(sql: string) -> Array<{ columns: string[], values: unknown[][] }>
//   db.close?()
//
// With sql.js that is simply: const SQL = await initSqlJs(...); openDatabase = () => new SQL.Database()
//
// Exports:
//   checkSql({ openDatabase, setup, query, solution }) -> Promise<CheckResult>
//   runSql({ openDatabase, setup, query })             -> Promise<{ stdout, error? }>
//   hasTopLevelOrderBy(sql)                            -> boolean
//   formatTable(columns, rows)                         -> string

const MAX_TABLE_ROWS = 50;
const MAX_CELL_CHARS = 40;
const FLOAT_TOLERANCE = 1e-9;

// ---------------------------------------------------------------------------
// SQL text helpers
// ---------------------------------------------------------------------------

/** Replaces comments and string literals with spaces so keyword scans cannot be fooled. */
function blankOutLiterals(sql) {
  let out = "";
  let i = 0;
  while (i < sql.length) {
    const c = sql[i];
    const next = sql[i + 1];
    if (c === "-" && next === "-") {
      while (i < sql.length && sql[i] !== "\n") (out += " "), i++;
    } else if (c === "/" && next === "*") {
      const end = sql.indexOf("*/", i + 2);
      const stop = end === -1 ? sql.length : end + 2;
      out += " ".repeat(stop - i);
      i = stop;
    } else if (c === "'" || c === '"' || c === "`" || c === "[") {
      const close = c === "[" ? "]" : c;
      out += " ";
      i++;
      while (i < sql.length) {
        if (sql[i] === close) {
          if (close !== "]" && sql[i + 1] === close) {
            out += "  ";
            i += 2;
            continue;
          }
          break;
        }
        out += " ";
        i++;
      }
      out += " ";
      i++;
    } else {
      out += c;
      i++;
    }
  }
  return out;
}

/** Splits on semicolons outside literals and returns the non-empty statements' blanked text. */
function statementsOf(sql) {
  return blankOutLiterals(sql)
    .split(";")
    .map((s) => s.trim())
    .filter(Boolean);
}

/**
 * True when the last statement has an ORDER BY at parenthesis depth zero, meaning the
 * final result order is specified. ORDER BY inside a subquery or a window `OVER (...)`
 * does not count.
 */
export function hasTopLevelOrderBy(sql) {
  const statements = statementsOf(sql);
  if (statements.length === 0) return false;
  const text = statements[statements.length - 1];
  let depth = 0;
  let flat = "";
  for (const c of text) {
    if (c === "(") depth++;
    else if (c === ")") depth--;
    flat += depth === 0 ? c : " ";
  }
  return /\border\s+by\b/i.test(flat);
}

// ---------------------------------------------------------------------------
// Values
// ---------------------------------------------------------------------------

function cellText(v) {
  if (v === null || v === undefined) return "NULL";
  if (v instanceof Uint8Array) return `x'${[...v].map((b) => b.toString(16).padStart(2, "0")).join("")}'`;
  if (typeof v === "string") return v;
  return String(v);
}

function rowText(row) {
  return `(${row.map((v) => (typeof v === "string" ? `'${v}'` : cellText(v))).join(", ")})`;
}

function sameValue(a, b) {
  if (typeof a === "number" && typeof b === "number") {
    if (Number.isInteger(a) && Number.isInteger(b)) return a === b;
    return Math.abs(a - b) <= FLOAT_TOLERANCE * Math.max(1, Math.abs(a), Math.abs(b));
  }
  if (a instanceof Uint8Array && b instanceof Uint8Array) return cellText(a) === cellText(b);
  return a === b;
}

function sameRow(a, b) {
  return a.length === b.length && a.every((v, i) => sameValue(v, b[i]));
}

/** A sortable key that treats nearly equal floats as equal. */
function rowKey(row) {
  return JSON.stringify(
    row.map((v) => {
      if (typeof v === "number") return ["n", Number.isInteger(v) ? v : Number(v.toPrecision(12))];
      if (v === null || v === undefined) return ["z"];
      if (v instanceof Uint8Array) return ["b", cellText(v)];
      return ["s", String(v)];
    }),
  );
}

export function formatTable(columns, rows) {
  const clip = (s) => (s.length > MAX_CELL_CHARS ? s.slice(0, MAX_CELL_CHARS - 3) + "..." : s);
  const shown = rows.slice(0, MAX_TABLE_ROWS).map((r) => r.map((v) => clip(cellText(v))));
  const head = columns.map(clip);
  const widths = head.map((h, i) => Math.max(h.length, ...shown.map((r) => r[i].length)));
  const line = (cells) => cells.map((c, i) => c.padEnd(widths[i])).join(" | ").trimEnd();
  const out = [line(head), widths.map((w) => "-".repeat(w)).join("-+-"), ...shown.map(line)];
  if (rows.length > MAX_TABLE_ROWS) out.push(`... ${rows.length - MAX_TABLE_ROWS} more rows`);
  out.push(`(${rows.length} row${rows.length === 1 ? "" : "s"})`);
  return out.join("\n") + "\n";
}

// ---------------------------------------------------------------------------
// Running
// ---------------------------------------------------------------------------

function errorText(e) {
  return e && typeof e === "object" && "message" in e ? String(e.message) : String(e);
}

/** Runs setup then query on a fresh database; returns the last result set (or empty). */
async function runOnFresh(openDatabase, setup, query) {
  const db = await openDatabase();
  try {
    if (setup) {
      try {
        db.exec(setup);
      } catch (e) {
        throw Object.assign(new Error(`setup.sql failed: ${errorText(e)}`), { stage: "setup" });
      }
    }
    let sets;
    try {
      sets = db.exec(query);
    } catch (e) {
      throw Object.assign(new Error(errorText(e)), { stage: "query" });
    }
    const last = sets.length ? sets[sets.length - 1] : { columns: [], values: [] };
    return { columns: last.columns, rows: last.values };
  } finally {
    if (typeof db.close === "function") db.close();
  }
}

function compareRows(got, want, ordered) {
  const results = [];
  const colsOk = got.columns.length === want.columns.length;
  results.push(
    colsOk
      ? { name: "Same number of columns", passed: true }
      : {
          name: "Same number of columns",
          passed: false,
          message: `got ${got.columns.length} (${got.columns.join(", ")}), expected ${want.columns.length} (${want.columns.join(", ")})`,
        },
  );

  const countOk = got.rows.length === want.rows.length;
  results.push(
    countOk
      ? { name: "Same number of rows", passed: true }
      : { name: "Same number of rows", passed: false, message: `got ${got.rows.length} rows, expected ${want.rows.length}` },
  );

  const name = ordered ? "Same rows in the same order" : "Same rows (any order)";
  if (!colsOk) {
    results.push({ name, passed: false, message: "fix the columns first" });
    return results;
  }

  if (ordered) {
    const n = Math.max(got.rows.length, want.rows.length);
    for (let i = 0; i < n; i++) {
      const g = got.rows[i];
      const w = want.rows[i];
      if (g && w && sameRow(g, w)) continue;
      const message = !g
        ? `row ${i + 1} is missing, expected ${rowText(w)}`
        : !w
          ? `row ${i + 1} is extra: ${rowText(g)}`
          : `row ${i + 1}: got ${rowText(g)}, expected ${rowText(w)}`;
      results.push({ name, passed: false, message });
      return results;
    }
    results.push({ name, passed: true });
    return results;
  }

  // Unordered: multiset difference, report the first missing and first unexpected row.
  const counts = new Map();
  for (const r of want.rows) counts.set(rowKey(r), (counts.get(rowKey(r)) || 0) + 1);
  let unexpected = null;
  for (const r of got.rows) {
    const k = rowKey(r);
    if (counts.get(k)) counts.set(k, counts.get(k) - 1);
    else if (!unexpected) unexpected = r;
  }
  const missing = want.rows.find((r) => {
    const k = rowKey(r);
    if (counts.get(k)) {
      counts.set(k, counts.get(k) - 1);
      return true;
    }
    return false;
  });
  if (!missing && !unexpected) {
    results.push({ name, passed: true });
  } else {
    const parts = [];
    if (unexpected) parts.push(`unexpected row ${rowText(unexpected)}`);
    if (missing) parts.push(`missing row ${rowText(missing)}`);
    results.push({ name, passed: false, message: parts.join("; ") });
  }
  return results;
}

/**
 * Runs the learner's query and the solution query, each on a fresh database built by
 * `setup`, and compares result rows. Column names are not compared, only values.
 * Order matters only when the solution has a top-level ORDER BY.
 */
export async function checkSql({ openDatabase, setup, query, solution }) {
  let want;
  try {
    want = await runOnFresh(openDatabase, setup, solution);
  } catch (e) {
    return { status: "error", results: [], stdout: "", error: `The exercise is broken: ${errorText(e)}` };
  }
  if (!query || !query.trim() || statementsOf(query).length === 0) {
    return { status: "error", results: [], stdout: "", error: "Write a query first." };
  }
  let got;
  try {
    got = await runOnFresh(openDatabase, setup, query);
  } catch (e) {
    const prefix = e.stage === "setup" ? "The exercise is broken: " : "Your query failed: ";
    return { status: "error", results: [], stdout: "", error: prefix + errorText(e) };
  }
  const stdout = formatTable(got.columns, got.rows);
  return { status: "done", results: compareRows(got, want, hasTopLevelOrderBy(solution)), stdout };
}

/** The Run action for SQL: run the query against a fresh database and print the result table. */
export async function runSql({ openDatabase, setup, query }) {
  try {
    const got = await runOnFresh(openDatabase, setup, query);
    return { stdout: got.columns.length ? formatTable(got.columns, got.rows) : "(no rows returned)\n" };
  } catch (e) {
    return { stdout: "", error: errorText(e) };
  }
}
