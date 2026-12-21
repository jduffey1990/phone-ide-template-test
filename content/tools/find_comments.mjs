// Finds comments in JavaScript and TypeScript for verify.py: reads a JSON object
// of key to { source, typescript } on stdin and prints a JSON object of key to
// the 1-based line of the first comment, or null when there is none. A source
// that does not parse gives null: the run of the exercise reports that error.
//
// Sucrase's tokenizer skips comments, so a comment can only sit in the gap
// between two tokens. Scanning the gaps, and not the whole text, is what keeps
// "//" inside a string, a template, or a regular expression from counting.

import { createRequire } from "node:module";

const { parse } = createRequire(import.meta.url)("sucrase/dist/parser");

function firstComment(source, typescript) {
  let tokens;
  try {
    tokens = parse(source, false, typescript, false).tokens;
  } catch {
    return null;
  }
  let pos = 0;
  for (const end of [...tokens.map((t) => [t.start, t.end]), [source.length, source.length]]) {
    const gap = source.slice(pos, end[0]);
    const at = gap.search(/\/\/|\/\*/);
    if (at !== -1) return source.slice(0, pos + at).split("\n").length;
    pos = end[1];
  }
  return null;
}

const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);
const items = JSON.parse(Buffer.concat(chunks).toString("utf8"));
const out = {};
for (const [key, { source, typescript }] of Object.entries(items)) out[key] = firstComment(source, typescript);
process.stdout.write(JSON.stringify(out));
