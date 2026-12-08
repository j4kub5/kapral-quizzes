#!/usr/bin/env python3
"""Validate the official Markdown quiz library and report all detectable issues."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {"pl", "en", "es"}
TAGS = {"law", "technology", "philosophy", "space", "science-fiction", "general", "history", "science", "chemistry"}
OPTION = re.compile(r"^\s*[-*+]\s+\[([ xX])\]\s+(\S.*)$")
HEADING = re.compile(r"^(#{1,3})(?:[ \t]+(.*)|$)")


def normalize(text):
    return " ".join(text.casefold().split())


def validate(root=ROOT):
    root = Path(root)
    errors, warnings = [], []
    seen, global_questions = set(), {}
    total_bytes = questions = 0

    def error(path, line, message):
        errors.append(f"{path}:{line}: {message}")

    def check_pack(path, text):
        nonlocal questions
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

        for line, value in enumerate(text.splitlines(), 1):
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
            elif option := OPTION.fullmatch(value):
                if question_line is None:
                    error(path, line, "answer outside question")
                else:
                    answers.append((line, option[1], option[2]))
        finish_question()
        finish_category()
        if title_count != 1:
            error(path, 1, "expected exactly one H1")
        if not 0 < count <= 10000:
            error(path, 1, "expected 1–10000 questions")
        questions += count
        return count

    try:
        raw = (root / "manifest.json").read_bytes()
        total_bytes = len(raw)
        if len(raw) > 256 * 1024:
            error("manifest.json", 1, "manifest exceeds 256 KiB")
        manifest = json.loads(raw)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        error("manifest.json", getattr(exc, "lineno", 1), str(exc))
        return errors, warnings
    if not isinstance(manifest, dict):
        error("manifest.json", 1, "expected object")
        return errors, warnings
    if type(manifest.get("schemaVersion")) is not int or manifest["schemaVersion"] != 1:
        error("manifest.json", 1, "expected schemaVersion 1")
    name = manifest.get("name")
    if not isinstance(name, str) or not 0 < len(name.strip()) <= 200:
        error("manifest.json", 1, "invalid name")
    for field in ("author", "description"):
        if field in manifest and not isinstance(manifest[field], str):
            error("manifest.json", 1, f"{field} must be a string")
    entries = manifest.get("packs")
    if not isinstance(entries, list):
        error("manifest.json", 1, "packs must be an array")
        entries = []
    elif len(entries) > 200:
        error("manifest.json", 1, "maximum 200 packs")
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
        file = root / path
        try:
            if not file.resolve().is_relative_to(root.resolve()) or any(root.joinpath(*parts[:i]).is_symlink() for i in range(1, len(parts)+1)):
                error(path, 1, "unsafe path or symlink")
                continue
            data = file.read_bytes()
            total_bytes += len(data)
            if not 0 < len(data) <= 512 * 1024:
                error(path, 1, "invalid pack size")
            check_pack(path, data.decode("utf-8"))
        except (OSError, UnicodeError, RuntimeError) as exc:
            error(path, 1, str(exc))
    if total_bytes > 10 * 1024 * 1024:
        error("manifest.json", 1, "library exceeds 10 MiB")
    actual = {p.relative_to(root).as_posix() for p in (root / "packs").rglob("*.md")}
    for path in sorted(actual - seen):
        error(path, 1, "not indexed in manifest")
    for path in sorted(seen - actual):
        error(path, 1, "indexed file missing")
    if not errors:
        print(f"Validated {len(entries)} packs, {questions} questions")
    return errors, warnings


if __name__ == "__main__":
    errors, warnings = validate()
    for message in warnings:
        print(f"WARNING: {message}")
    for message in errors:
        print(f"ERROR: {message}")
    raise SystemExit(1 if errors else 0)
