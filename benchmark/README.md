# Accuracy benchmark

    python -m benchmark.run legit      # opens about 200 well-known sites
    python -m benchmark.run phishing   # never contacts the phishing sites

- `legit.txt` holds well-known legitimate links, Israeli sites first.
- Phishing links come from the local OpenPhish copy. They are not committed.
- The phishing run leaves the source list out of the check and may only open WHOIS connections (`guard.py`). It cannot see redirects, certificates or page content, so its score is partial.
- Results per link are written to `benchmark/results/`, which is not committed.

## With site identity, 2027-01-02

The rules were written while looking at the 2026-12-30 phishing list, then measured once on a newer list with no links in common. Do not tune against a list and then report its score.

| Measure | Result |
|---|---|
| New phishing caught without a list match | 113/236 (47.9%); the previous rules catch 33/236 (14.0%) on the same links |
| Phishing sites caught, counting each site once | 92/193 (47.7%) |
| Phishing reported as an official site | 0/236 |
| False alarms on legitimate sites | 2/233 (0.9%), see below |
| Domain age known, legitimate / phishing | 89% / 34% |

- The two false alarms were 012.net.il (invalid certificate) and hotmobile.co.il. The second was missing from the official list and was added after the run.
- The legitimate list also grew by 34 links, including names that look like brands. Some rules were adjusted after seeing those links, so that part is not an independent test.
- Most of what is still missed is on shared hosting with an ordinary name, where only the page content gives it away.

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
