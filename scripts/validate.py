#!/usr/bin/env python3
"""Validate the official Markdown quiz library and report all detectable issues."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {"pl", "en", "es"}
TAGS = {"law", "technology", "philosophy", "space", "science-fiction", "general", "history", "science", "chemistry"}
OPTION = re.compile(r"^ {0,3}[-*+][ \t]+\[([ xX])\][ \t]+(\S.*)$")
LIST_ITEM = re.compile(r"^ {0,3}(?:[-*+]|\d{1,9}[.)])(?:[ \t]+.*|$)")
FENCE = re.compile(r"^ {0,3}(\x60{3,}|~{3,}).*$")
HEADING = re.compile(r"^(#{1,3})(?:[ \t]+(.*)|$)")


def normalize(text):
    return " ".join(text.casefold().split())


def valid_text(value, limit):
    return isinstance(value, str) and len(value.encode("utf-16-le", errors="surrogatepass")) // 2 <= limit


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def read_manifest(root, errors):
    total_bytes = 0

    def error(path, line, message):
        errors.append(f"{path}:{line}: {message}")

    try:
        raw = (root / "manifest.json").read_bytes()
        total_bytes = len(raw)
        if len(raw) > 256 * 1024:
            error("manifest.json", 1, "manifest exceeds 256 KiB")
        manifest = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object, parse_constant=reject_constant)
    except (OSError, ValueError, RecursionError) as exc:
        error("manifest.json", getattr(exc, "lineno", 1), str(exc))
        return None, total_bytes
    if not isinstance(manifest, dict):
        error("manifest.json", 1, "expected object")
        return None, total_bytes
    if type(manifest.get("schemaVersion")) is not int or manifest["schemaVersion"] != 1:
        error("manifest.json", 1, "expected schemaVersion 1")
    name = manifest.get("name")
    if not valid_text(name, 200) or not name.strip():
        error("manifest.json", 1, "invalid name")
    for field, limit in (("author", 200), ("description", 2048)):
        if field in manifest and not valid_text(manifest[field], limit):
            error("manifest.json", 1, f"{field} must be a string of at most {limit} UTF-16 code units")
    entries = manifest.get("packs")
    if not isinstance(entries, list):
        error("manifest.json", 1, "packs must be an array")
        entries = []
    elif len(entries) > 200:
        error("manifest.json", 1, "maximum 200 packs")
    paths = []
    seen = set()
    for index, entry in enumerate(entries):
        label = f"packs[{index}]"
        if not isinstance(entry, dict):
            error("manifest.json", 1, f"{label}: expected object")
            continue
        path, lang, tags = (entry.get(k) for k in ("path", "language", "tags"))
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags) or len(tags) != len(set(tags)) or not set(tags) <= TAGS:
            error("manifest.json", 1, f"{label}: invalid tags")
        if not isinstance(lang, str) or lang not in LANGUAGES:
            error("manifest.json", 1, f"{label}: invalid language")
            continue
        if not isinstance(path, str) or len(path) > 512:
            error("manifest.json", 1, f"{label}: invalid path")
            continue
        parts = path.split("/")
        if len(parts) < 3 or parts[:2] != ["packs", lang] or not path.endswith(".md") or not all(p not in {".", ".."} and p.strip() == p and re.fullmatch(r"[\w. -]+", p) for p in parts):
            error("manifest.json", 1, f"{label}: unsafe or mismatched path {path!r}")
            continue
        if path in seen:
            error("manifest.json", 1, f"{label}: duplicate path {path}")
            continue
        seen.add(path)
        paths.append(path)
    return paths, total_bytes


def check_pack(path, text, global_questions, errors, warnings):
    def error(path, line, message):
        errors.append(f"{path}:{line}: {message}")

    title_count = count = category_count = 0
    categories, local_questions = set(), set()
    category_line = question_line = None
    answers = []

    def finish_question():
        if question_line is None:
            return
        if not 2 <= len(answers) <= 20:
            error(path, question_line, "expected 2–20 answers")
        if sum(mark.lower() == "x" for _, mark, _ in answers) != 1:
            error(path, question_line, "expected exactly one correct answer")
        unique = set()
        for line, _, answer in answers:
            key = normalize(answer)
            if key in unique:
                error(path, line, "duplicate answer")
            unique.add(key)

    def finish_category():
        if category_line is not None and category_count == 0:
            error(path, category_line, "empty category")

    fence = None
    for line, value in enumerate(text.splitlines(), 1):
        if fence:
            if re.fullmatch(r" {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}[ \t]*", value):
                fence = None
            continue
        opening = FENCE.match(value)
        if opening:
            fence = opening[1]
            continue
        if value.startswith(("    ", "\t")):
            continue
        heading = HEADING.fullmatch(value)
        if heading:
            level, name = len(heading[1]), (heading[2] or "").strip()
            finish_question()
            question_line = None
            answers = []
            if not name:
                error(path, line, "empty heading")
            if level == 1:
                finish_category()
                category_line = None
                title_count += 1
                if title_count > 1 or count or categories:
                    error(path, line, "H1 must appear once before categories")
            elif level == 2:
                finish_category()
                if title_count != 1:
                    error(path, line, "H2 requires a preceding H1")
                category_line, category_count = line, 0
                key = normalize(name)
                if key in categories:
                    error(path, line, "duplicate category")
                categories.add(key)
            else:
                if category_line is None or title_count != 1:
                    error(path, line, "H3 requires H1 and H2")
                question_line = line
                count += 1
                category_count += 1
                key = normalize(name)
                if key in local_questions:
                    error(path, line, "duplicate question")
                elif key:
                    previous = global_questions.setdefault(key, (path, line))
                    if previous[0] != path:
                        warnings.append(f"{path}:{line}: duplicate question also in {previous[0]}:{previous[1]}")
                local_questions.add(key)
        elif LIST_ITEM.fullmatch(value):
            option = OPTION.fullmatch(value)
            if question_line is None:
                error(path, line, "answer outside question")
            elif not option:
                error(path, line, "expected nonempty task-list answer")
            else:
                answers.append((line, option[1], option[2]))
    finish_question()
    finish_category()
    if title_count != 1:
        error(path, 1, "expected exactly one H1")
    if not 0 < count <= 10000:
        error(path, 1, "expected 1–10000 questions")
    return count


def validate(root=ROOT, *, counts=None):
    root = Path(root)
    errors, warnings = [], []
    global_questions = {}
    pack_counts = {}

    def error(path, line, message):
        errors.append(f"{path}:{line}: {message}")

    paths, total_bytes = read_manifest(root, errors)
    if paths is None:
        return errors, warnings
    seen = set(paths)
    for path in paths:
        parts = path.split("/")
        file = root / path
        try:
            if not file.resolve().is_relative_to(root.resolve()) or any(root.joinpath(*parts[:i]).is_symlink() for i in range(1, len(parts)+1)):
                error(path, 1, "unsafe path or symlink")
                continue
            data = file.read_bytes()
            total_bytes += len(data)
            if not 0 < len(data) <= 512 * 1024:
                error(path, 1, "invalid pack size")
            pack_counts[path] = check_pack(path, data.decode("utf-8-sig"), global_questions, errors, warnings)
        except (OSError, UnicodeError, RuntimeError) as exc:
            error(path, 1, str(exc))
    if total_bytes > 10 * 1024 * 1024:
        error("manifest.json", 1, "library exceeds 10 MiB")
    actual = {p.relative_to(root).as_posix() for p in (root / "packs").rglob("*.md")}
    for path in sorted(actual - seen):
        error(path, 1, "not indexed in manifest")
    for path in sorted(seen - actual):
        error(path, 1, "indexed file missing")
    if counts is not None:
        counts.update(pack_counts)
    return errors, warnings


if __name__ == "__main__":
    counts = {}
    errors, warnings = validate(counts=counts)
    for path, count in counts.items():
        print(f"{path}: {count} questions")
    for message in warnings:
        print(f"WARNING: {message}")
    for message in errors:
        print(f"ERROR: {message}")
    if not errors:
        print(f"Validated {len(counts)} packs, {sum(counts.values())} questions")
    raise SystemExit(1 if errors else 0)
