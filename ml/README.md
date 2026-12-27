# ML / AI Assets

This folder holds shared machine-learning assets and experiment scripts.

## Contents

- `data/skills_taxonomy.json` — the canonical 87-skill taxonomy used by:
  - resume skill extraction (`backend/app/ai/taxonomy.py`)
  - job-description skill extraction
  - skill-gap classification (beginner/intermediate/advanced priorities)
  - learning-resource suggestions

  Each entry: `{name, category (technical|soft|language), aliases[], level}`.
  Extend it freely — the backend reloads it on process start.

## Production algorithm implementations

The production matching/parsing implementations live in
`backend/app/ai/` (kept there so the API can import them without path hacks):

- `resume_parser.py` — PDF/DOCX text extraction + NLP field extraction
- `taxonomy.py` — taxonomy loading and word-boundary skill matching
- `matcher.py` — TF-IDF vectorization, cosine similarity, optional
  Sentence-Transformer blending, weighted explainable scoring
- `interview_bank.py` — curated interview question dataset
- `llm.py` — OpenAI-compatible client with labeled demo-mode fallback

## Experiments

Drop notebooks/scripts here (e.g. embedding-model evaluation, weight
tuning sweeps). Any change to scoring weights should be made in
`backend/app/core/config.py` (`matching_weights`) and covered by
`backend/tests/test_matching.py`.