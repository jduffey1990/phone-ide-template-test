"""Validate content/exercises and write content/exercises.json.

Usage: python3 content/tools/pack.py [--check]

  --check   validate only, do not write exercises.json

Stdlib only, plus one call to node (content/tools/strip_ts.mjs) that derives the
JavaScript variant of a multi-language problem from its TypeScript variant.
Output is deterministic: same inputs, byte-identical file.
Any contract violation stops the run with the offending path and a non-zero exit.
"""

import ast
import json
import os
import re
import subprocess
import sys

CONTENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXERCISES_DIR = os.path.join(CONTENT_DIR, "exercises")
OUTPUT_PATH = os.path.join(CONTENT_DIR, "exercises.json")

LAYOUT_PATH = os.path.join(CONTENT_DIR, "catalog.json")
LAYOUT_ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

# (id, title, group). The group is the section a folder sits under on the Home screen.
CATEGORIES = [
    ("python", "Python", "languages"),
    ("typescript", "TypeScript", "languages"),
    ("javascript", "JavaScript", "languages"),
    ("dsa", "DSA", "problems"),
    ("http", "HTTP", "problems"),
    ("django", "Django", "frameworks"),
    ("express", "Express", "frameworks"),
    ("vue", "Vue", "frameworks"),
    ("sql", "SQL", "frameworks"),
]
GROUPS = [("languages", "Languages"), ("problems", "Any language"), ("frameworks", "Frameworks and SQL")]
# Categories whose entries are problems with one variant per language, at
# content/exercises/<category>/<slug>/ (no track level).
MULTI_CATEGORIES = ("dsa", "http")
# Variant languages of a problem, in dropdown order.
VARIANT_LANGUAGES = ("python", "typescript", "javascript")
TRACKS = [
    ("fundamentals", "Fundamentals"),
    ("one-liners", "One-liners"),
    ("async", "Async"),
    ("framework", "Framework"),
    ("queries", "Queries"),
]
# True when content/catalog.json replaced the folders above with a fork's own.
# The rules that tie a language or a track to one built-in folder then do not apply.
CUSTOM_LAYOUT = False


class ContentError(Exception):
    pass


def load_layout(path=LAYOUT_PATH):
    """A fork's own folders, from content/catalog.json, or None when the file is absent.

    {
      "categories": [{"id": "warmups", "title": "Warm-ups", "multi": false}],
      "tracks": [{"id": "basics", "title": "Basics"}]
    }

    `multi` marks a folder of multi-language problems (no track level), like dsa.
    `tracks` may be left out when every folder is `multi`.
    `groups` and a category's `group` are optional: the app lists a connected
    repo's folders under the repo's own name.
    """
    if not os.path.isfile(path):
        return None

    def bad(message):
        raise ContentError(f"catalog.json: {message}")

    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except json.JSONDecodeError as e:
        bad(f"invalid JSON: {e}")
    if not isinstance(doc, dict):
        bad("must be a JSON object")
    unknown = sorted(set(doc) - {"groups", "categories", "tracks"})
    if unknown:
        bad(f"unknown field(s): {', '.join(unknown)}")

    def entries(key, extra, default=None):
        items = doc.get(key, default)
        if not isinstance(items, list) or not items:
            bad(f"'{key}' must be a non-empty list")
        seen = set()
        for item in items:
            if not isinstance(item, dict) or not {"id", "title"} <= set(item) or set(item) - {"id", "title"} - extra:
                bad(f"each entry of '{key}' has 'id' and 'title'" + (f", and optionally {', '.join(sorted(extra))}" if extra else ""))
            if not isinstance(item["id"], str) or not LAYOUT_ID_RE.match(item["id"]):
                bad(f"'{key}' id {item['id']!r} must be lowercase letters, digits, and single dashes")
            if not isinstance(item["title"], str) or not item["title"].strip():
                bad(f"'{key}' entry '{item['id']}' needs a title")
            if EM_DASH in item["title"] or EMOJI_RE.search(item["title"]):
                bad(f"em dash or emoji in the title of '{item['id']}'")
            if item["id"] in seen:
                bad(f"'{key}' lists '{item['id']}' twice")
            seen.add(item["id"])
        return items

    groups = entries("groups", set(), [{"id": "sets", "title": "Problem sets"}])
    group_ids = [g["id"] for g in groups]
    categories = entries("categories", {"group", "multi"})
    for c in categories:
        if c.get("group", group_ids[0]) not in group_ids:
            bad(f"category '{c['id']}' names group '{c['group']}', which is not listed")
        if not isinstance(c.get("multi", False), bool):
            bad(f"category '{c['id']}': 'multi' is true or false")
    multi = tuple(c["id"] for c in categories if c.get("multi", False))
    if len(multi) == len(categories) and "tracks" not in doc:
        tracks = []
    else:
        tracks = entries("tracks", set())
    return {
        "groups": [(g["id"], g["title"]) for g in groups],
        "categories": [(c["id"], c["title"], c.get("group", group_ids[0])) for c in categories],
        "multi": multi,
        "tracks": [(t["id"], t["title"]) for t in tracks],
    }


def apply_layout(layout):
    global CATEGORIES, GROUPS, MULTI_CATEGORIES, TRACKS, CATEGORY_IDS, TRACK_IDS, CUSTOM_LAYOUT
    if layout is not None:
        CATEGORIES, GROUPS, MULTI_CATEGORIES, TRACKS = layout["categories"], layout["groups"], layout["multi"], layout["tracks"]
        CUSTOM_LAYOUT = True
    CATEGORY_IDS = [c for c, _, _ in CATEGORIES]
    TRACK_IDS = [t for t, _ in TRACKS]


EXT = {"python": "py", "javascript": "js", "typescript": "ts", "vue": "vue", "sql": "sql"}
ORIGINS = ("authored",)
FRAMEWORK_CATEGORIES = ("django", "express", "vue")

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
EM_DASH = "\u2014"
# Pictographic emoji blocks, plus the emoji variation selector.
EMOJI_RE = re.compile("[\U0001f000-\U0001faff\ufe0f]")

# Pyodide's Python version. Exercises must parse with this grammar.
PYODIDE_PYTHON = (3, 12)

META_FIELDS = {
    "title": str,
    "language": str,
    "collection": str,
    "order": int,
    "minutes": int,
    "idea": (str, type(None)),
    "origin": str,
    "source": (str, type(None)),
}
PROBLEM_FIELDS = {
    "title": str,
    "collection": str,
    "order": int,
    "minutes": int,
    "idea": str,
    "variants": dict,
    "formerly": list,
}
STRIP_TS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "strip_ts.mjs")
# TypeScript that sucrase turns into runtime code instead of deleting, so the
# derived JavaScript would not be the same program minus its types.
TS_NOT_STRIPPABLE = [
    (re.compile(r"^\s*(export\s+)?(declare\s+)?(const\s+)?enum\s", re.M), "an enum"),
    (re.compile(r"^\s*(export\s+)?(declare\s+)?namespace\s", re.M), "a namespace"),
    (re.compile(r"constructor\s*\([^)]*\b(private|public|protected|readonly)\s"), "a constructor parameter property"),
]


def fail(path, message):
    raise ContentError(f"{os.path.relpath(path, CONTENT_DIR)}: {message}")


def read_text(path):
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    text = text.replace("\r\n", "\n")
    if EM_DASH in text:
        line = text[: text.index(EM_DASH)].count("\n") + 1
        fail(path, f"em dash character on line {line}, use a comma, colon, full stop, or plain dash")
    m = EMOJI_RE.search(text)
    if m:
        line = text[: m.start()].count("\n") + 1
        fail(path, f"emoji on line {line}")
    return text


def sorted_dirs(path):
    """Sorted subdirectory names; any stray file (other than dotfiles) is a violation."""
    names = []
    for name in sorted(os.listdir(path)):
        if name.startswith("."):
            continue
        full = os.path.join(path, name)
        if not os.path.isdir(full):
            fail(full, "unexpected file, only directories belong here")
        names.append(name)
    return names


def read_meta(path, fields):
    try:
        meta = json.loads(read_text(path))
    except json.JSONDecodeError as e:
        fail(path, f"invalid JSON: {e}")
    if not isinstance(meta, dict):
        fail(path, "must be a JSON object")
    unknown = sorted(set(meta) - set(fields))
    if unknown:
        fail(path, f"unknown field(s): {', '.join(unknown)}")
    for field, types_ in fields.items():
        if field not in meta:
            fail(path, f"missing field '{field}'")
        value = meta[field]
        if isinstance(value, bool) or not isinstance(value, types_):
            fail(path, f"field '{field}' has the wrong type: {value!r}")
    if not meta["title"].strip():
        fail(path, "title is empty")
    if not meta["collection"].strip():
        fail(path, "collection is empty")
    if meta["minutes"] <= 0:
        fail(path, "minutes must be positive")
    return meta


def check_origin(path, origin, source, where=""):
    if origin not in ORIGINS:
        fail(path, f"{where}origin must be one of {', '.join(ORIGINS)}")
    if origin == "authored":
        if source is not None:
            fail(path, f"{where}authored work has source null")
    elif not source or not isinstance(source, str):
        fail(path, f"{where}imported work needs 'source', the original path relative to the home directory")


def load_meta(path):
    meta = read_meta(path, META_FIELDS)
    if meta["language"] not in EXT:
        fail(path, f"unknown language '{meta['language']}', expected one of {', '.join(EXT)}")
    check_origin(path, meta["origin"], meta["source"])
    if meta["origin"] == "authored" and not (meta["idea"] or "").strip():
        fail(path, "authored exercises need an 'idea' sentence")
    return meta


def check_python_syntax(path, text):
    try:
        ast.parse(text, os.path.basename(path), feature_version=PYODIDE_PYTHON)
    except SyntaxError as e:
        fail(path, f"does not parse as Python {PYODIDE_PYTHON[0]}.{PYODIDE_PYTHON[1]}: {e.msg} (line {e.lineno})")


def load_exercise(category, track, slug, path):
    """One exercise, validated, in the Contract 2 shape.

    For a multi-language problem the JavaScript variant may still hold a
    "derive" marker instead of code: pass the result through derive_javascript.
    """
    if category in MULTI_CATEGORIES:
        return load_problem(category, slug, path)
    if not SLUG_RE.match(slug):
        fail(path, "slug must be lowercase letters, digits, and single dashes")

    meta_path = os.path.join(path, "exercise.json")
    if not os.path.isfile(meta_path):
        fail(meta_path, "required file is missing")
    meta = load_meta(meta_path)
    language = meta["language"]
    ext = EXT[language]

    if not CUSTOM_LAYOUT:
        if (language == "sql") != (category == "sql"):
            fail(path, f"language '{language}' does not fit category '{category}': sql goes with sql only")
        if track == "queries" and category != "sql":
            fail(path, "the queries track is for the sql category")
        if track == "framework" and category not in FRAMEWORK_CATEGORIES:
            fail(path, f"the framework track is for {', '.join(FRAMEWORK_CATEGORIES)}")

    allowed = {"exercise.json", "prompt.md", f"stub.{ext}", f"solution.{ext}", "explanation.md"}
    if language == "sql":
        allowed.add("setup.sql")
    else:
        allowed.add(f"tests.{ext}")
    present = {n for n in os.listdir(path) if not n.startswith(".")}
    for name in sorted(present - allowed):
        fail(os.path.join(path, name), f"unexpected file for a {language} exercise (allowed: {', '.join(sorted(allowed))})")

    required = ["prompt.md", f"stub.{ext}"]
    if meta["origin"] == "authored":
        required.append(f"solution.{ext}")
    if language == "sql":
        required.append("setup.sql")
    for name in required:
        if name not in present:
            fail(os.path.join(path, name), "required file is missing")

    def opt(name):
        full = os.path.join(path, name)
        return read_text(full) if name in present else None

    files = {
        "prompt": opt("prompt.md"),
        "stub": opt(f"stub.{ext}"),
        "solution": opt(f"solution.{ext}"),
        "tests": opt(f"tests.{ext}"),
        "setup": opt("setup.sql"),
        "explanation": opt("explanation.md"),
    }
    if not files["prompt"].strip():
        fail(os.path.join(path, "prompt.md"), "prompt is empty")
    if language == "python":
        for key in ("stub", "solution", "tests"):
            if files[key] is not None:
                check_python_syntax(os.path.join(path, f"{key}.py"), files[key])

    for field in ("title", "collection", "idea"):
        value = meta[field]
        if value and (EM_DASH in value or EMOJI_RE.search(value)):
            fail(os.path.join(path, "exercise.json"), f"em dash or emoji in '{field}'")

    return {
        "id": f"{category}/{track}/{slug}",
        "category": category,
        "track": track,
        "collection": meta["collection"],
        "order": meta["order"],
        "title": meta["title"],
        "minutes": meta["minutes"],
        "idea": meta["idea"],
        "prompt": files["prompt"],
        "setup": files["setup"],
        "explanation": files["explanation"],
        # The original path ("source") stays in exercise.json for tracing an
        # import back to its file, but is not shipped: it names private folders.
        "variants": [
            {
                "language": language,
                "stub": files["stub"],
                "solution": files["solution"],
                "tests": files["tests"],
                "notes": None,
                "origin": meta["origin"],
                "derived": False,
            }
        ],
        "formerly": [],
    }


# ---------------------------------------------------------------------------
# Multi-language problems (dsa, http)
# ---------------------------------------------------------------------------

_JS_DEF_RE = re.compile(r"^(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\*?|class|const|let|var)\s+([A-Za-z_$][\w$]*)", re.M)


def top_level_names(language, src):
    """Names a stub declares at the top level: what a prompt must not mention."""
    if language == "python":
        tree = ast.parse(src)
        return {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    return set(_JS_DEF_RE.findall(src))


def check_prompt_is_neutral(path, prompt, names):
    """A shared prompt names no function: snake_case and camelCase belong to one language.

    Any declared name written as a call, `name(`, is a violation. So is a bare
    name that is visibly an identifier (has an underscore or an inner capital).
    A one-word name such as `compress` is also an English word, so it is only
    caught in call form.
    """
    for name in sorted(names):
        looks_like_code = "_" in name.strip("_") or re.search(r"[a-z0-9][A-Z]", name)
        pattern = rf"(?<![\w$]){re.escape(name)}(?![\w$])" if looks_like_code else rf"(?<![\w$.]){re.escape(name)}\("
        m = re.search(pattern, prompt)
        if m:
            line = prompt[: m.start()].count("\n") + 1
            fail(path, f"line {line} names `{name}` from a stub; a shared prompt says what, in words, and the stub carries the signature")


def load_problem(category, slug, path):
    if not SLUG_RE.match(slug):
        fail(path, "slug must be lowercase letters, digits, and single dashes")
    meta_path = os.path.join(path, "exercise.json")
    if not os.path.isfile(meta_path):
        fail(meta_path, "required file is missing")
    meta = read_meta(meta_path, PROBLEM_FIELDS)
    if not meta["idea"].strip():
        fail(meta_path, "a problem needs an 'idea' sentence")

    allowed = {"exercise.json", "prompt.md", "explanation.md"}
    for lang in VARIANT_LANGUAGES:
        ext = EXT[lang]
        allowed |= {f"stub.{ext}", f"solution.{ext}", f"tests.{ext}", f"explanation.{ext}.md"}
    present = {n for n in os.listdir(path) if not n.startswith(".")}
    for name in sorted(present - allowed):
        fail(os.path.join(path, name), "unexpected file for a multi-language problem")
    if "prompt.md" not in present:
        fail(os.path.join(path, "prompt.md"), "required file is missing")

    def opt(name):
        return read_text(os.path.join(path, name)) if name in present else None

    prompt = opt("prompt.md")
    if not prompt.strip():
        fail(os.path.join(path, "prompt.md"), "prompt is empty")

    code = {lang: {k: opt(f"{k}.{EXT[lang]}") for k in ("stub", "solution", "tests")} for lang in VARIANT_LANGUAGES}
    on_disk = [lang for lang in VARIANT_LANGUAGES if any(v is not None for v in code[lang].values())]
    declared = meta["variants"]
    if sorted(declared) != sorted(on_disk):
        fail(meta_path, f"'variants' lists {sorted(declared)} but the code files on disk are for {sorted(on_disk)}")
    for lang, info in declared.items():
        if not isinstance(info, dict) or set(info) != {"origin", "source"}:
            fail(meta_path, f"variants.{lang} must be an object with exactly 'origin' and 'source'")
        check_origin(meta_path, info["origin"], info["source"], f"variants.{lang}: ")

    variants = []
    for lang in VARIANT_LANGUAGES:
        ext = EXT[lang]
        files = code[lang]
        derive = {}
        if lang == "javascript" and "typescript" in on_disk:
            # Any file the JavaScript variant lacks is the TypeScript one with its types removed.
            for key, value in files.items():
                if value is None:
                    for rx, what in TS_NOT_STRIPPABLE:
                        if rx.search(code["typescript"][key]):
                            fail(
                                os.path.join(path, f"{key}.ts"),
                                f"uses {what}, which does not strip to plain JavaScript: write {key}.js by hand or avoid it",
                            )
                    derive[key] = code["typescript"][key]
        elif lang not in on_disk:
            continue
        for key, value in files.items():
            if value is None and key not in derive:
                fail(os.path.join(path, f"{key}.{ext}"), "required file is missing: every variant has a stub, a solution and tests")
        if lang == "python":
            for key, value in files.items():
                check_python_syntax(os.path.join(path, f"{key}.py"), value)
        origin = declared[lang]["origin"] if lang in declared else declared["typescript"]["origin"]
        variant = {
            "language": lang,
            "stub": files["stub"],
            "solution": files["solution"],
            "tests": files["tests"],
            "notes": opt(f"explanation.{ext}.md"),
            "origin": origin,
            "derived": bool(derive),
        }
        if derive:
            variant["derive"] = derive
        variants.append(variant)
    if not variants:
        fail(path, "a problem needs at least one variant")
    for lang in VARIANT_LANGUAGES:
        if f"explanation.{EXT[lang]}.md" in present and lang not in [v["language"] for v in variants]:
            fail(os.path.join(path, f"explanation.{EXT[lang]}.md"), f"notes for {lang}, but the problem has no {lang} variant")

    names = set()
    for v in variants:
        stub = v["stub"] if v["stub"] is not None else v["derive"]["stub"]
        names |= top_level_names(v["language"], stub)
    names.discard("main")
    check_prompt_is_neutral(os.path.join(path, "prompt.md"), prompt, names)

    new_id = f"{category}/{slug}"
    formerly = []
    for item in meta["formerly"]:
        if not isinstance(item, dict) or set(item) != {"id", "language"} or item["language"] not in VARIANT_LANGUAGES:
            fail(meta_path, "each 'formerly' entry is {\"id\": old exercise id, \"language\": python, typescript or javascript}")
        formerly.append({"from": item["id"], "to": new_id, "language": item["language"]})

    for field in ("title", "collection", "idea"):
        if EM_DASH in meta[field] or EMOJI_RE.search(meta[field]):
            fail(meta_path, f"em dash or emoji in '{field}'")

    return {
        "id": new_id,
        "category": category,
        "track": None,
        "collection": meta["collection"],
        "order": meta["order"],
        "title": meta["title"],
        "minutes": meta["minutes"],
        "idea": meta["idea"],
        "prompt": prompt,
        "setup": None,
        "explanation": opt("explanation.md"),
        "variants": variants,
        "formerly": formerly,
    }


def derive_javascript(exercises):
    """Fills every pending derived JavaScript file, in one node call. Mutates in place."""
    items = []
    for e in exercises:
        for v in e["variants"]:
            for key, source in v.get("derive", {}).items():
                # Stub and solution are what the learner reads, so they are also formatted.
                items.append({"key": f'{e["id"]}\n{key}', "source": source, "format": key != "tests"})
    out = {}
    if items:
        try:
            proc = subprocess.run(
                ["node", STRIP_TS], input=json.dumps(items), capture_output=True, text=True, cwd=os.path.dirname(STRIP_TS)
            )
        except FileNotFoundError:
            raise ContentError("node is needed to derive JavaScript variants and was not found")
        if proc.returncode != 0:
            raise ContentError("strip_ts.mjs failed: " + (proc.stderr.strip().splitlines() or ["no output"])[-1])
        out = json.loads(proc.stdout)
    for e in exercises:
        for v in e["variants"]:
            for key in v.pop("derive", {}):
                v[key] = out[f'{e["id"]}\n{key}']
    return exercises


def iter_exercise_dirs(root=EXERCISES_DIR):
    """Yields (category, track, slug, path) for every exercise directory, checking the tree shape."""
    if not os.path.isdir(root):
        fail(root, "exercises directory is missing")
    for category in sorted_dirs(root):
        cat_path = os.path.join(root, category)
        if category not in CATEGORY_IDS:
            fail(cat_path, f"unknown category, expected one of {', '.join(CATEGORY_IDS)}")
        for track in sorted_dirs(cat_path):
            track_path = os.path.join(cat_path, track)
            if category in MULTI_CATEGORIES:
                yield category, None, track, track_path
                continue
            if track not in TRACK_IDS:
                fail(track_path, f"unknown track, expected one of {', '.join(TRACK_IDS)}")
            for slug in sorted_dirs(track_path):
                yield category, track, slug, os.path.join(track_path, slug)


def folder_key(e):
    return e["category"] if e["track"] is None else f'{e["category"]}/{e["track"]}'


COLLECTIONS_FILE = os.path.join(os.path.dirname(EXERCISES_DIR), "collections.json")


def load_collection_ranks(exercises):
    """Display order of collections inside a track, from content/collections.json.

    The file maps "category/track" (or just "category" for dsa and http) to
    collection names in teaching order.
    Collections it does not list sort after the listed ones, by name.
    A listed name that matches no exercise is an error, so a rename cannot
    silently drop a collection back to alphabetical order.
    """
    if not os.path.isfile(COLLECTIONS_FILE):
        return lambda e: 0
    with open(COLLECTIONS_FILE, encoding="utf-8") as f:
        listed = json.load(f)
    present = {(folder_key(e), e["collection"]) for e in exercises}
    ranks = {}
    for key, names in listed.items():
        if len(set(names)) != len(names):
            fail(COLLECTIONS_FILE, f"duplicate collection name under '{key}'")
        for i, name in enumerate(names):
            if (key, name) not in present:
                fail(COLLECTIONS_FILE, f"'{name}' under '{key}' matches no exercise")
            ranks[(key, name)] = i
    unlisted = max((len(n) for n in listed.values()), default=0)
    return lambda e: ranks.get((folder_key(e), e["collection"]), unlisted)


def load_exercises(root=EXERCISES_DIR):
    """Every exercise under root, validated and sorted per Contract 2."""
    exercises = derive_javascript([load_exercise(*entry) for entry in iter_exercise_dirs(root)])
    check_formerly(exercises)
    rank = load_collection_ranks(exercises)
    exercises.sort(
        key=lambda e: (
            CATEGORY_IDS.index(e["category"]),
            -1 if e["track"] is None else TRACK_IDS.index(e["track"]),
            rank(e),
            e["collection"],
            e["order"],
            e["id"],
        )
    )
    return exercises


def check_formerly(exercises):
    """An old id maps to one variant, and is not also a live id."""
    live = {e["id"] for e in exercises}
    seen = {}
    for e in exercises:
        for m in e["formerly"]:
            path = os.path.join(EXERCISES_DIR, e["id"], "exercise.json")
            if m["from"] in live:
                fail(path, f"'formerly' names {m['from']}, which still exists")
            if m["from"] in seen:
                fail(path, f"'formerly' names {m['from']}, already claimed by {seen[m['from']]}")
            if m["language"] not in [v["language"] for v in e["variants"]]:
                fail(path, f"'formerly' maps {m['from']} to {m['language']}, which is not a variant here")
            seen[m["from"]] = e["id"]


def build(exercises):
    doc = {
        "version": 2,
        "groups": [{"id": i, "title": t} for i, t in GROUPS],
        "categories": [{"id": i, "title": t, "group": g} for i, t, g in CATEGORIES],
        "tracks": [{"id": i, "title": t} for i, t in TRACKS],
        # Old id to new id and language, in each problem's own order: the app moves
        # stored progress across once (see ProgressStore).
        "migrations": [m for e in exercises for m in e["formerly"]],
        "exercises": [{k: v for k, v in e.items() if k != "formerly"} for e in exercises],
    }
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


# verify.py imports this module and reads the folder lists, so the layout is
# settled at import. A broken catalog.json is reported where the tool is run.
try:
    apply_layout(load_layout())
except ContentError as e:
    print(f"pack: {e}", file=sys.stderr)
    sys.exit(1)


def main(argv):
    check_only = "--check" in argv[1:]
    try:
        exercises = load_exercises()
    except ContentError as e:
        print(f"pack: {e}", file=sys.stderr)
        return 1
    if check_only:
        print(f"pack: {len(exercises)} exercises valid")
        return 0
    text = build(exercises)
    tmp = OUTPUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, OUTPUT_PATH)
    print(f"pack: wrote {len(exercises)} exercises to {os.path.relpath(OUTPUT_PATH, os.getcwd())}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
