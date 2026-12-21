// Mac-side runner used by verify.py: reads one job as JSON on stdin, runs it through the
// shared harness, prints a sentinel line followed by the JSON result.
//
// Job: { kind: "javascript" | "typescript" | "sql", mode: "check" | "run",
//        code, tests?, setup?, solution? }
//
// TypeScript is stripped here (not in the harness) with the same sucrase options the
// device uses: see content/harness/README.md.

import { readFileSync } from "node:fs";

const SENTINEL = "@@PHONE_IDE_RESULT@@";

export const SUCRASE_OPTIONS = { transforms: ["typescript"], disableESTransforms: true };

async function stripTypes(source) {
  const { transform } = await import("sucrase");
  return transform(source, SUCRASE_OPTIONS).code;
}

async function main() {
  const job = JSON.parse(readFileSync(0, "utf8"));
  if (job.mode === "check") {
    // Checks are offline (Contract 3): real fetch fails loudly.
    globalThis.fetch = () => Promise.reject(new Error("network is off during checks, pass a fake instead"));
  }
  let result;
  if (job.kind === "sql") {
    const { checkSql, runSql } = await import("../harness/sql_check.js");
    const initSqlJs = (await import("sql.js")).default;
    const SQL = await initSqlJs();
    const openDatabase = () => new SQL.Database();
    result =
      job.mode === "run"
        ? await runSql({ openDatabase, setup: job.setup, query: job.code })
        : await checkSql({ openDatabase, setup: job.setup, query: job.code, solution: job.solution });
  } else {
    const { checkJs, runJs } = await import("../harness/js_harness.js");
    let code = job.code;
    let tests = job.tests;
    if (job.kind === "typescript") {
      try {
        code = await stripTypes(code);
      } catch (e) {
        return emit({ status: "error", results: [], stdout: "", error: `Your code did not load: ${e.message}` });
      }
      if (tests != null) tests = await stripTypes(tests);
    }
    result = job.mode === "run" ? await runJs({ code }) : await checkJs({ code, tests });
  }
  emit(result);
}

function emit(result) {
  process.stdout.write("\n" + SENTINEL + JSON.stringify(result) + "\n");
  process.exit(0);
}

main().catch((e) => {
  process.stdout.write("\n" + SENTINEL + JSON.stringify({ status: "error", results: [], stdout: "", error: `runner crashed: ${e.stack || e}` }) + "\n");
  process.exit(0);
});
