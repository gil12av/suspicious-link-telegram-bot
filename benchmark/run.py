"""
Measures how often the bot is right.

    python -m benchmark.run legit      # opens the well-known sites in legit.txt
    python -m benchmark.run phishing   # never contacts the phishing sites

Phishing links come from the local OpenPhish copy. That list is left out of the
check, otherwise the bot would score 100% by looking up its own answers.
"""

import argparse
import json
import logging
import re
import time
from collections import Counter, defaultdict
from dataclasses import asdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from benchmark.guard import whois_only
from core.config import config
from core.schemas import UrlResult, Verdict
from services import link_checker
from services.feeds import FEEDS, FeedCheck, check_feeds
from services.url_utils import Resolution, extract_urls, get_host

HERE = Path(__file__).parent
WARNED = {Verdict.DANGEROUS, Verdict.SUSPICIOUS}


def load_legit() -> dict[str, str]:
    """url -> category"""
    links, category = {}, ""
    for line in (HERE / "legit.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("["):
            category = line.strip("[]")
        elif line and not line.startswith("#"):
            links[line] = category
    return links


def load_phishing() -> tuple[list[str], str]:
    """The links and the date of the list. Reads the local copy, does not download."""
    feed = FEEDS[0]
    urls = list(dict.fromkeys(feed.parse(feed.path.read_bytes())))
    return urls, time.strftime("%Y-%m-%d", time.localtime(feed.path.stat().st_mtime))


def whole_link_found(url: str) -> bool:
    return extract_urls(f"היי, תסתכל על {url}, זה דחוף") == [url]


def run(urls: list[str], workers: int) -> list[UrlResult]:
    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(link_checker.analyze_url, urls))


def analyze_phishing(urls: list[str], workers: int) -> tuple[list[UrlResult], int]:
    """Full analysis, except that the site is never opened. Returns blocked attempts too."""
    def not_opened(url):
        return Resolution(url, None, [url])

    unchecked = FeedCheck(unavailable=[feed.name for feed in FEEDS])
    attempts: list = []
    with patch.object(link_checker, "resolve_url", not_opened), \
         patch.object(link_checker, "check_ssl_valid", lambda netloc: None), \
         patch.object(link_checker, "check_feeds", lambda urls: unchecked), \
         whois_only(attempts):
        return run(urls, workers), len(attempts)


def percent(part: int, whole: int) -> str:
    return f"{part}/{whole} ({100 * part / whole:.1f}%)" if whole else "0/0"


def report_legit(links: dict[str, str], results: list[UrlResult]) -> None:
    by_category = defaultdict(Counter)
    for category, result in zip(links.values(), results):
        by_category[category][result.verdict] += 1
    for category, counts in by_category.items():
        print(f"  {category:32}", ", ".join(f"{v.value}: {n}" for v, n in counts.items()))
    for result in results:
        if result.verdict in WARNED:
            reason = result.reasons[0]
            print(f"  FALSE ALARM  {result.original_url}  {reason}")
        elif result.verdict is Verdict.INCOMPLETE:
            print(f"  NOT REACHED  {result.original_url}")
    print("False alarms:", percent(sum(r.verdict in WARNED for r in results), len(results)))
    print("Incomplete:  ", percent(sum(r.verdict is Verdict.INCOMPLETE for r in results), len(results)))


def report_phishing(results: list[UrlResult]) -> None:
    reasons = Counter(
        re.sub(r"\d+", "N", reason)
        for r in results if r.verdict in WARNED
        for reason in r.reasons
    )
    for reason, count in reasons.most_common():
        print(f"  {count:4}  {reason}")
    print("Caught without the source list:", percent(sum(r.verdict in WARNED for r in results), len(results)))
    print("Wrongly 'official':            ", percent(sum(r.verdict is Verdict.OFFICIAL for r in results), len(results)))
    print("Wrongly 'no findings':         ", percent(sum(r.verdict is Verdict.NO_FINDINGS for r in results), len(results)))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["legit", "phishing"])
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    started = time.time()

    if args.kind == "legit":
        links = load_legit()
        urls = list(links)
        config.visit_sites = True  # known legitimate sites only
        check_feeds([])  # loads the lists once, before the threads start
        results = run(urls, args.workers)
        report_legit(links, results)
    else:
        urls, date = load_phishing()
        results, blocked = analyze_phishing(urls, args.workers)
        print(f"OpenPhish list from {date}, {len({get_host(u) for u in urls})} sites")
        report_phishing(results)
        print("Blocked contact attempts:", blocked)

    print("Whole link extracted:", percent(sum(map(whole_link_found, urls)), len(urls)))
    print("Domain age known:    ", percent(sum(r.domain_age_days is not None for r in results), len(results)))
    print(f"Took {time.time() - started:.0f}s")

    out = HERE / "results" / f"{args.kind}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(
        [{**asdict(r), "verdict": r.verdict.value} for r in results], ensure_ascii=False, indent=1
    ), encoding="utf-8")


if __name__ == "__main__":
    main()
