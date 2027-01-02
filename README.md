# Suspicious Link Telegram Bot

Telegram bot (ClickSafe) that analyzes messages and URLs to detect phishing / suspicious links using:
- Threat-intel URL feeds (OpenPhish + URLhaus)
- Technical checks (domain age via WHOIS, SSL validation, where redirects lead)

## Features
- Automatic link extraction
- OpenPhish & URLhaus integration
- One verdict per link: dangerous, suspicious, official address, no warning signs, or could not fully check
- Says which checks could not run instead of treating them as clean
- An experimental ML classifier runs but is not shown, because it has not been measured yet
- Telegram message response per detected URL

## Current project status (brief)
- **Working end-to-end path**: `bot.py` → `app/telegram_bot.py` → `core/pipeline.py` → `services/*` + `ml/ml_infer.py`
- **Tests**: run on every pull request with GitHub Actions (Python 3.12)
- **Known “project hygiene” notes**
  - Feed refresh downloads files into `feeds/` and caches with TTL (first run can be slower)
  - ML inference expects a saved model at `ml/models/text_clf.joblib` (train via `ml/train_text_classifier.py`)

## Repo structure (high level)
- `bot.py`: runner (loads `.env`, starts the bot)
- `app/telegram_bot.py`: Telegram handlers and bot lifecycle
- `core/pipeline.py`: orchestrates extraction → technical analysis → ML → aggregation
- `core/config.py`: configuration (BOT_TOKEN, paths, feed URLs, TTL, timeouts)
- `core/conversation.py`: Hebrew replies to messages without a link, help and safety advice
- `core/formatters.py`: Hebrew reply for a checked link
- `services/brands.py`: official domains of known brands
- `services/site_identity.py`: recognises official addresses, imitations and shared hosting
- `core/verdict.py`: turns all check results into one verdict
- `services/url_utils.py`: URL extraction, normalization and redirect following (blocks internal addresses)
- `services/feeds.py`: threat-feed download + local matching
- `services/link_checker.py`: WHOIS, SSL and the full technical analysis of a link
- `ml/`: training + inference code (`ml/ml_infer.py`, `ml/train_text_classifier.py`, `ml/ml_features.py`)
- `tests/`: pytest suite

## Setup & run
### 1) Create a virtualenv and install dependencies

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -U pip
python -m pip install -r requirements.txt
```

### 2) Configure environment
- Copy `.env.example` to `.env` and set `BOT_TOKEN`.
- Optional: set `URLHAUS_AUTH_KEY` (free from https://auth.abuse.ch/). Without it, URLhaus is reported as not checked.
- `VISIT_SITES=1` lets the bot open the links it is sent. Set it only on an isolated server. When it is off, most answers are incomplete.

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
