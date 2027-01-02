# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Activate virtualenv (required before all commands)
source .venv/bin/activate

# Run the bot
python bot.py

# Run all tests
python -m pytest

# Run a single test file
python -m pytest tests/test_pipeline.py -v

# Train the ML model (required before first run)
python ml/train_text_classifier.py

# npm shortcuts (optional)
npm run start    # bot
npm run test     # pytest
npm run train    # ml training
```

## Architecture

The pipeline: `bot.py` → `app/telegram_bot.py` → `core/pipeline.py` → `services/*` + `ml/ml_infer.py`

**`core/pipeline.py`** is the central orchestrator — `analyze_message()` extracts URLs, runs technical analysis on each, runs ML classification, then returns a `MessageAnalysis` object.

**`core/schemas.py`** defines the data contracts (`MessageAnalysis`, `AnalysisResult`, `UrlResult`, `MlResult`) passed between layers.

**`core/verdict.py`** turns the check results into one `Verdict`. A check that could not run must be reported as not checked, never as clean. The ML result is computed but not shown to users until it is measured.

**`services/`**:
- `url_utils.py` — URL extraction, normalization, redirect following; `PublicOnlySession` blocks internal addresses, use it for every request to a user-supplied URL
- `link_checker.py` — WHOIS domain age, SSL validation, `analyze_url()`
- `feeds.py` — OpenPhish + URLhaus threat feed download, local caching with TTL, host and path matching

**`ml/`**:
- `ml_infer.py` — loads `ml/models/text_clf.joblib` and runs inference; the model file must exist (train first)
- `train_text_classifier.py` — trains and saves the scikit-learn pipeline
- `ml_features.py` — feature engineering shared between training and inference

**`core/config.py`** — single source for BOT_TOKEN, feed URLs, TTL, model path, timeouts.

## Key notes

- Threat feeds are downloaded to `feeds/` on first use and cached with TTL — first run may be slow.
- ML model must be trained before running: `ml/models/text_clf.joblib` must exist.
- `.env` must contain `BOT_TOKEN` (copy from `.env.example`); `URLHAUS_AUTH_KEY` is optional.
- The bot opens user links only when `VISIT_SITES=1`. Set it only on an isolated server, never on a personal computer.
- `python -m benchmark.run legit|phishing` measures accuracy; the phishing run must never contact the sites (`benchmark/guard.py`).
- `services/brands.py` makes the bot say "this is the official address", so add a domain only after confirming it in an independent source, and never one where anyone can publish a page.
- Users see Hebrew only. Address them in gender-neutral wording, lead with the verdict, and never suggest that a site is guaranteed safe. Replies are Telegram HTML, so escape anything that comes from a message or a link.
- Never log message text, links, the bot token or the URLhaus key (it is part of the feed URL).
- Python 3.12 is used (`.venv` and CI).
