# Accuracy benchmark

    python -m benchmark.run legit      # opens about 200 well-known sites
    python -m benchmark.run phishing   # never contacts the phishing sites

- `legit.txt` holds well-known legitimate links, Israeli sites first.
- Phishing links come from the local OpenPhish copy. They are not committed.
- The phishing run leaves the source list out of the check and may only open WHOIS connections (`guard.py`). It cannot see redirects, certificates or page content, so its score is partial.
- Results per link are written to `benchmark/results/`, which is not committed.

## Baseline, 2026-12-30

| Measure | Result |
|---|---|
| False alarms on legitimate sites | 4/199 (2.0%) |
| Legitimate sites that could not be fully checked | 4/199 (2.0%) |
| New phishing caught without a list match | 15/300 (5.0%) |
| Phishing reported as "no findings" | 0/300, because every result was incomplete or suspicious |
| Whole link extracted | 499/499 |
| Domain age known, legitimate / phishing | 48% / 20% |

What it shows:

- Three of the four false alarms come from counting redirects.
- 164 of the 232 phishing sites are on shared hosting platforms or IP addresses, where domain age says nothing.
- All 15 catches come from a very new domain.
