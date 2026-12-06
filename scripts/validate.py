#!/usr/bin/env python3
"""Check manifest v1 and Markdown task-list question structure."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {"pl", "en", "es"}
TAGS = {"law", "technology", "philosophy", "space", "science-fiction", "general", "history", "science", "chemistry"}
OPTION = re.compile(r"^\s*[-*+]\s+\[([ xX])\]\s+\S", re.M)

def validate():
    raw = (ROOT / "manifest.json").read_bytes()
    assert len(raw) <= 256 * 1024, "Manifest exceeds 256 KiB"
    manifest = json.loads(raw)
    assert type(manifest["schemaVersion"]) is int and manifest["schemaVersion"] == 1
    assert isinstance(manifest["name"], str) and 0 < len(manifest["name"].strip()) <= 200
    entries = manifest["packs"]
    assert isinstance(entries, list) and len(entries) <= 200
    seen = set()
    total_bytes = len(raw)
    questions = 0
    for entry in entries:
        path, lang, tags = entry["path"], entry["language"], entry["tags"]
        assert isinstance(path, str) and len(path) <= 512
        parts = path.split("/")
        assert lang in LANGUAGES and parts[:2] == ["packs", lang] and path.endswith(".md")
        assert all(p not in {".", ".."} and p.strip() == p and re.fullmatch(r"[\w. -]+", p) for p in parts), path
        assert path not in seen, path
        seen.add(path)
        assert isinstance(tags, list) and len(tags) == len(set(tags)) and set(tags) <= TAGS, path
        file = ROOT / path
        assert file.resolve().is_relative_to(ROOT.resolve()) and not any(p.is_symlink() for p in [file, *file.parents] if p != ROOT.parent), path
        data = file.read_bytes()
        total_bytes += len(data)
        assert 0 < len(data) <= 512 * 1024 and total_bytes <= 10 * 1024 * 1024, path
        text = data.decode("utf-8")
        assert re.search(r"^# .+", text, re.M), path
        blocks = re.split(r"^### ", text, flags=re.M)[1:]
        assert 0 < len(blocks) <= 10000, path
        for n, block in enumerate(blocks, 1):
            options = OPTION.findall(block)
            assert block.splitlines()[0].strip(), (path, n)
            assert 2 <= len(options) <= 20 and sum(x.lower() == "x" for x in options) == 1, (path, n)
        questions += len(blocks)
        print(f"{path}: {len(blocks)} questions")
    actual = {p.relative_to(ROOT).as_posix() for p in (ROOT / "packs").rglob("*.md")}
    assert actual == seen, f"Manifest/file mismatch: {actual ^ seen}"
    print(f"Validated {len(entries)} packs, {questions} questions")

if __name__ == "__main__":
    validate()
