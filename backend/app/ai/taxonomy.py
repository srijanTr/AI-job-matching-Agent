"""Skills taxonomy loader and skill extraction from free text.

The taxonomy lives in ``ml/data/skills_taxonomy.json`` so it can be shared
and extended without touching application code.  Skills are matched with
word-boundary regexes over the cleaned (lowercased) text, including all
declared aliases.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from app.ai.text_utils import clean_text, normalize_skill

_TAXONOMY_PATH = (
    Path(__file__).resolve().parents[3] / "ml" / "data" / "skills_taxonomy.json"
)


@lru_cache
def load_taxonomy() -> dict:
    with open(_TAXONOMY_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache
def _skill_lookup() -> dict[str, dict]:
    """Map alias/normalized-name -> canonical skill record."""
    lookup: dict[str, dict] = {}
    for skill in load_taxonomy()["skills"]:
        keys = {skill["name"].lower(), normalize_skill(skill["name"])}
        keys.update(a.lower() for a in skill.get("aliases", []))
        for key in keys:
            lookup[key] = skill
    return lookup


@lru_cache
def _compiled_patterns() -> list[tuple[re.Pattern, dict]]:
    patterns = []
    for key, skill in _skill_lookup().items():
        pattern = re.compile(r"(?<![a-z0-9+#])" + re.escape(key) + r"(?![a-z0-9])")
        patterns.append((pattern, skill))
    return patterns


def extract_skills(text: str) -> list[dict]:
    """Return unique skills found in text: [{name, category, level}]."""
    cleaned = clean_text(text)
    found: dict[str, dict] = {}
    for pattern, skill in _compiled_patterns():
        if pattern.search(cleaned) and skill["name"] not in found:
            found[skill["name"]] = {
                "name": skill["name"],
                "category": skill["category"],
                "level": skill.get("level", "beginner"),
            }
    return list(found.values())


def extract_skill_names(text: str) -> list[str]:
    return [s["name"] for s in extract_skills(text)]


def skill_info(name: str) -> dict | None:
    return _skill_lookup().get(normalize_skill(name))


def all_skill_names(category: str | None = None) -> list[str]:
    skills = load_taxonomy()["skills"]
    if category:
        skills = [s for s in skills if s["category"] == category]
    return [s["name"] for s in skills]