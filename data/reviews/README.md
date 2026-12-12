# Review exports

Place **public** Groww Play Store review exports here (CSV or JSON).

| | |
| --- | --- |
| App | Groww (`com.nextbillion.groww`) |
| Listing | https://play.google.com/store/apps/details?id=com.nextbillion.groww&hl=en_IN |
| Window | Roughly last 8–12 weeks |
| Allowed | Public exports only |
| Not allowed | Scraping behind store logins or ToS-violating automation |

## Expected columns (flexible)

| Field | Required |
| --- | --- |
| `text` | Yes (for theming / quotes) |
| `date` | Yes (for lookback filter) |
| `rating` | Preferred |
| `title` | Optional |
| `app_package` / package id | Optional (filter when multi-app) |

## Sample files

| File | Purpose |
| --- | --- |
| `sample_groww_reviews.csv` | Synthetic public-style Groww reviews for ingest plumbing |
| `sample_pii_fixture.csv` | Synthetic PII cases for sanitize tests (identity columns + in-text leaks) |

## Sanitize filters (Phase 2)

After PII scrub, reviews are also cleaned / filtered:

| Rule | Behavior |
| --- | --- |
| Emojis | Stripped from title and text (review kept) |
| Min length | Bodies with fewer than `min_review_words` (default **8**) are dropped |
| Language | Non-English bodies are dropped when `english_only` is on (default) |

Replace or supplement with a real **public** export before production runs.

Do not commit exports that contain real reviewer PII. Prefer scrubbed or synthetic samples in git.
