# Suspicious Link Telegram Bot

Telegram bot (ClickSafe) that analyzes messages and URLs to detect phishing / suspicious links using:
- Threat-intel URL feeds (OpenPhish + URLhaus)
- Technical checks (domain age via WHOIS, SSL validation, redirect counting, URL normalization/expansion)
- ML-based classification (scikit-learn pipeline)

## Features
- Automatic link extraction
- OpenPhish & URLhaus integration
- Rule-based recommendation text
- ML label + confidence
- Telegram message response per detected URL

## Current project status (brief)
- **Working end-to-end path**: `bot.py` → `app/telegram_bot.py` → `core/pipeline.py` → `services/*` + `ml/ml_infer.py`
- **Test coverage**: unit tests exist for URL utils, feeds logic, and pipeline smoke tests (`27 passed`)
- **Known “project hygiene” notes**
  - `linkChecker.py` is a **legacy** script; the maintained implementation is `services/link_checker.py`
  - Feed refresh downloads files into `feeds/` and caches with TTL (first run can be slower)
  - ML inference expects a saved model at `ml/models/text_clf.joblib` (train via `ml/train_text_classifier.py`)

## Repo structure (high level)
- `bot.py`: runner (loads `.env`, starts the bot)
- `app/telegram_bot.py`: Telegram handlers and bot lifecycle
- `core/pipeline.py`: orchestrates extraction → technical analysis → ML → aggregation
- `core/config.py`: configuration (BOT_TOKEN, paths, feed URLs, TTL, timeouts)
- `services/url_utils.py`: URL extraction/normalization/expansion
- `services/feeds.py`: threat-feed download + local matching
- `services/link_checker.py`: WHOIS/SSL/redirects + rule-based recommendation
- `ml/`: training + inference code (`ml/ml_infer.py`, `ml/train_text_classifier.py`, `ml/ml_features.py`)
- `tests/`: pytest suite

## Setup & run
### 1) Create a virtualenv and install dependencies

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -U pip
python -m pip install -r requirements.txt
```

### 2) Configure environment
- Copy `.env.example` to `.env` and set `BOT_TOKEN`.

### 3) Run the bot

```bash
. .venv/bin/activate
python bot.py
```

### 4) Run tests

```bash
. .venv/bin/activate
python -m pytest
```

## Helpful npm scripts (optional)
If you prefer, you can use `package.json` scripts as shortcuts:
- `npm run venv`
- `npm run start`
- `npm run test`
- `npm run train`

## Disclaimer
Educational and defensive security purposes only.
