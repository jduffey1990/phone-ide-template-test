// Derives JavaScript from TypeScript for pack.py: reads a JSON array of
// { key, source, format } on stdin and prints a JSON object of key to code.
//
// Types are removed with the same sucrase options the runners use (see
// content/harness/README.md), so the derived file is the program the device
// would have run for the TypeScript variant. With `format`, the result is then
// formatted with the editor's Prettier version and options, so the Format
// button is a no-op on a derived stub.
//
// Coupling: PRETTIER_OPTIONS and the prettier version in package.json mirror
// editor/src/tools.worker.js and editor/package.json.

import { transform } from "sucrase";
import * as prettier from "prettier";

const SUCRASE_OPTIONS = { transforms: ["typescript"], disableESTransforms: true };
const PRETTIER_OPTIONS = { printWidth: 80, tabWidth: 2, semi: true, singleQuote: false, trailingComma: "all" };

// Read stdin as a stream: a synchronous read of a pipe fails with EAGAIN once the
// input is larger than what the writer has delivered so far.
const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);
const items = JSON.parse(Buffer.concat(chunks).toString("utf8"));
const out = {};
for (const { key, source, format } of items) {
  try {
    let code = transform(source, SUCRASE_OPTIONS).code;
    if (format) code = await prettier.format(code, { ...PRETTIER_OPTIONS, parser: "babel" });
    out[key] = code;
  } catch (e) {
    console.error(`${key.replace("\n", " ")}: ${String(e.message).split("\n")[0]}`);
    process.exit(1);
  }
}
process.stdout.write(JSON.stringify(out));
