# Kapral Papkłiz — official quiz library

Official quiz content for [Kapral Papkłiz](https://kapral-pk.onrender.com/).

The root `manifest.json` indexes Markdown packs in `packs/pl`, `packs/en` and `packs/es`. Kapral reads the public repository over HTTPS. Keep paths stable to preserve pack favorites and question text stable to preserve answer history.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the canonical pack format and maintenance rules, and [AGENTS.md](AGENTS.md) for agent instructions. The manifest array defines the default package order.

Validate before submitting a pull request:

```sh
python3 -m unittest discover -s tests -v
python3 scripts/validate.py
```

See the [Kapral application repository](https://github.com/j4kub5/kapral) for implementation details. Correct answers are public. The Metakapral tutorial remains in the application repository.

No new content license is granted by this migration; existing rights remain unchanged.

Teaching-specific quizzes are maintained separately in [dydaktyka](https://github.com/j4kub5/dydaktyka), with its own root Kapral manifest.

## Reference quizzes

The three `packs/{pl,en,es}/fallback-general.md` packs contain the same 20 general-knowledge questions in Polish, English and Spanish, including the integral, existential quantifier and Euler identity for MathJax regression checks. They are byte-identical to the application's bundled emergency packs and share their paths so that pack IDs, favorites and question history remain stable when switching between the official library and the emergency fallback. Keep these reference copies synchronized with the application; do not use them to replace the rest of the official library.
