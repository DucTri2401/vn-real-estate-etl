# Data quality report

**PASS** (17 PASS, 0 WARN, 0 FAIL), checked 2026-12-28 00:16

Created by `python src/check_quality.py`. Do not edit by hand.

| Status | Layer | Check | Value | Limit |
| --- | --- | --- | ---: | ---: |
| PASS | raw | Raw table is not empty | 0 | 0 |
| PASS | staging | Raw rows = clean + rejected (difference) | 0 | 0 |
| PASS | staging | Rows both clean and rejected | 0 | 0 |
| PASS | staging | Repeated raw_row | 0 | 0 |
| PASS | staging | Price outside the limits of its house type | 0 | 0 |
| PASS | staging | Area outside 10-1000 m2 | 0 | 0 |
| PASS | staging | Posted date in the future | 0 | 0 |
| PASS | staging | Codes with a wrong length (lost leading zero) | 0 | 0 |
| PASS | staging | Listings posted twice with identical values | 0 | 0 |
| PASS | staging | Listings without a ward code (%) | 0.0 | 1 |
| PASS | staging | Listings without a posted date (%) | 0.0 | 1 |
| PASS | staging | Reject reasons far above their usual share | 0 | 0 |
| PASS | mart | Fact rows = staging rows (difference) | 0 | 0 |
| PASS | mart | Total of prices = staging (difference) | 0 | 0 |
| PASS | mart | Repeated listing in fact | 0 | 0 |
| PASS | mart | Repeated location key | 0 | 0 |
| PASS | mart | Fact rows without a matching dimension | 0 | 0 |
