# LLM vs. Rules: Detecting Bad Data in Housing Listings

[![tests](https://github.com/DucTri2401/vn-real-estate-etl/actions/workflows/tests.yml/badge.svg)](https://github.com/DucTri2401/vn-real-estate-etl/actions/workflows/tests.yml)

Can an LLM find wrong prices and areas better than the hand-written filter in this repo's ETL pipeline? I labeled 200 listings by hand and compared the filter, three LLM prompts, an LLM agent and a hybrid on quality, speed and cost.

This is data-quality anomaly detection, not fraud detection.

## Key findings

1. **The LLM caught more anomalies but raised more false alarms.** The best single-call prompt reached 95.1% recall and 89.9% precision. The rules reached 70.9% and 98.6%.
2. **Most of that gain is on judgment calls, not clear errors.** 21 of the 30 anomalies the rules missed were expensive houses that I judged unrealistic, with no obvious typo. On clear errors alone, the LLM showed no measurable F1 advantage over the rules (91.7% vs. 92.9%).
3. **Reference data mattered more than the agent.** Adding local price and area statistics raised F1 from 80.8% to 92.5%. An agent that looked up similar data itself scored about the same (91.5%) at 2.3 times the cost.
4. **Precision falls sharply at realistic rates.** About half of the test set is anomalous, but only an estimated 3.7% of all listings are. There, LLM precision drops from 90% to roughly 38% (95% CI 17–75%).

**What I would use**

| Goal | Method | Why |
| --- | --- | --- |
| Remove bad rows automatically | Rules | Almost no false alarms, free, instant |
| Build a queue for human review | Hybrid | Higher recall than the rules on the test set, with only 3.6% of listings sent to the LLM |
| Miss as little as possible | LLM with reference data | Highest recall, but most alerts would be false |

## Method

**Data.** 77,543 Hanoi listings from 2019–2020, after removing rows with missing key fields and duplicates, including reposts on other dates.

**Test set.** The rules flag only 1.7% of listings, so a random sample would contain too few anomalies. I used a stratified sample of 200 test and 30 dev listings:

| Stratum | Test listings |
| --- | --- |
| Flagged by rules: price too low / too high / area | 25 / 35 / 15 |
| Passed, but price close to a rule limit | 35 |
| Passed, but length × width far from the area | 20 |
| Passed, everything else | 70 |

**Labels.** I labeled every listing by hand using a [written guide](labeling_guide.md), without seeing the rule output, before any LLM call on the test set. Result: 103 anomalies, 95 normal, 2 unsure. Unsure listings are excluded from the main metrics.

**Methods compared**

| Name | Input | API calls per listing |
| --- | --- | --- |
| Rules | Fixed price and area limits from [`src/transform.py`](../src/transform.py) | 0 |
| A | The listing only | 1 |
| B | A + local median price | 1 |
| D | A + local price and area percentiles | 1 |
| C (agent) | A + two lookup tools it can call | 2.2 on average, 4 at most |
| Hybrid | The agent, only for suspicious listings: flagged by the rules, close to a limit, or with mismatched dimensions | 0 for 96.4% of listings |

All LLM methods use `gemini-3.5-flash-lite` with the same instructions and return `{reason, is_anomaly, confidence}`.

**Avoiding leakage**
- Rule limits are never given to the LLM. A unit test checks the instructions for them.
- Reference statistics exclude all dev and test listings.
- Prompts were tuned on the dev set only, in one revision. Prompts, labels and metrics were committed before the test results were known.

**Reliability.** Timeouts, retries with backoff, response caching, JSON validation, and a trace of every tool call. Invalid output goes to human review and is never treated as normal. All 800 test answers were valid. Temporary server errors during the run were retried automatically.

## Results

Test set, 198 labeled listings, 95% bootstrap confidence intervals:

| Method | Precision | Recall | F1 | False positives | Median latency | Cost per 1,000 listings |
| --- | --- | --- | --- | --- | --- | --- |
| Rules | **98.6%** [96–100] | 70.9% [67–76] | 82.5% [79–86] | **1** | < 0.01 ms | $0 |
| A | 84.2% [79–90] | 77.7% [70–85] | 80.8% [76–86] | 15 | 1.7 s* | $0.34 |
| B | 90.2% [85–95] | 89.3% [83–95] | 89.8% [86–94] | 10 | 1.0 s | $0.35 |
| D | 89.9% [85–95] | **95.1%** [91–99] | **92.5%** [89–96] | 11 | 1.0 s | $0.37 |
| C (agent) | 89.0% [84–94] | 94.2% [89–98] | 91.5% [88–95] | 12 | 1.6 s | $0.85 |
| Hybrid | 91.4% [87–96] | 93.2% [88–97] | 92.3% [89–96] | 9 | – | $0.03 |

\* A ran on the free tier, the others on the paid tier. Measured under equal conditions on 30 listings, A and B were equally fast (0.76 s and 0.77 s).

Costs use list prices of $0.30 per million input tokens and $2.50 per million output tokens (December 2026).

<details>
<summary>Confusion matrices</summary>

| Method | True positive | False positive | False negative | True negative |
| --- | --- | --- | --- | --- |
| Rules | 73 | 1 | 30 | 94 |
| A | 80 | 15 | 23 | 80 |
| B | 92 | 10 | 11 | 85 |
| D | 98 | 11 | 5 | 84 |
| C (agent) | 97 | 12 | 6 | 83 |
| Hybrid | 96 | 9 | 7 | 86 |

</details>

**Which differences are real?** F1 difference on the same listings:

| Comparison | Difference | 95% CI | Conclusion |
| --- | --- | --- | --- |
| A − Rules | −0.017 | [−0.079, +0.038] | Not distinguishable |
| B − A | +0.089 | [+0.043, +0.142] | Reference price helps |
| D − B | +0.027 | [−0.015, +0.069] | Not distinguishable |
| Agent − D | −0.009 | [−0.040, +0.019] | Not distinguishable |
| Hybrid − Rules | +0.098 | [+0.053, +0.142] | Hybrid is better on this sample |

**Clear errors vs. judgment calls.** I fixed this split before the test run. Judgment calls are prices I labeled too high without a specific typo to explain them.

| Recall | Rules | A | B | D | C (agent) | Hybrid |
| --- | --- | --- | --- | --- | --- | --- |
| Clear errors (74) | 87.8% | 90.5% | 93.2% | 97.3% | 93.2% | 91.9% |
| Judgment calls (29) | 27.6% | 44.8% | 79.3% | 89.7% | 96.6% | 96.6% |

F1 without the judgment calls, which I added after seeing the results: Rules 92.9%, D 91.7%. The difference is −0.011 [−0.067, +0.042].

**Estimate for all 77,543 listings**, weighting each stratum by its real size:

| Method | Precision | Recall | Listings flagged |
| --- | --- | --- | --- |
| Rules | 97% [91–100] | 45% [25–78] | about 1,300 |
| D | 38% [17–75] | 97% [90–100] | about 7,300 |
| Hybrid | 81% [72–92] | 58% [32–99] | about 2,000 |

These are rough estimates. Each listing in the "everything else" stratum stands for 1,068 real ones, and a single anomaly found there makes up 38% of the estimated total.

**Is the LLM's confidence useful?** Partly. For D, answers with confidence of at least 0.95 were right 97% of the time (144 listings), and those at 0.85 or below 72% (36 listings). That is enough to sort a review queue, not to approve results automatically.

## Error analysis

**Rules: 30 missed, 1 false alarm**
- 21 misses are expensive houses priced just under the limits, mostly alley houses at 226–286 million VND/m² (limit: 300). A lower limit might catch many of them. Testing that fairly needs a new test set.
- 4 misses are areas that contradict length × width, which the rules never check.
- The false alarm is a 2,400 m² villa in a rural district.

**Prompt D: 5 missed, 11 false alarms**
- **Dimension typos (4 false alarms).** A listing with 38 m² and "10 m × 37 m" is flagged, although the width is probably 3.7 m and the price and area are fine. The instructions say to ignore this case, and the model still fails at it.
- **Ordinary listings called too cheap (3 false alarms).** Example: a street-front house at 65 million VND/m² where the district median is 148.
- **Very expensive alley houses (3 misses).** The model tends to explain them with a "prime location" that the listing never mentions.
- **One listing fooled every method:** 44 m² with dimensions of 4 m × 4 m.

**Agent.** It looked something up for 199 of 200 listings, although the instructions told it to skip obvious cases. In practice it behaved like a slower version of prompt D.

## Limitations

- **One annotator who is not a real-estate expert**, at a median of 10 seconds per listing. I have not yet measured how consistently I would label the same listings again.
- **Labels and prompts share evidence.** I saw reference prices and areas while labeling, and B, C, D and the hybrid receive similar data. This probably favours them, especially on judgment calls.
- **I wrote the rules myself**, with limits chosen by looking at the full dataset. This may bias both the labels and the baseline.
- **A first labeling pass was discarded** because my reading of the guide had changed. I relabeled everything before any LLM call, but had already seen the listings and discussed how to apply the rules to some of them with an AI assistant. Details are in the [guide](labeling_guide.md).
- **Small sample.** Estimates for the full dataset have wide intervals.
- **One model, one city, one period.** Results may not transfer.

**Next steps:** measure label consistency, add a second annotator, label more random listings to narrow the estimates, and test a stricter price limit on fresh data.

## How to run

Run everything from the repository root.

```bash
pip install -r requirements.txt
python -m pytest llm_eval/tests -q     # 59 tests, no API key needed
python -m llm_eval.report test         # rebuild the results from saved predictions
python -m llm_eval.errors              # rebuild the error table
```

`requirements.txt` was created on Windows. The report also needs `data/raw/VN_housing_dataset.csv` from [Kaggle](https://www.kaggle.com/datasets/ladcva/vietnam-housing-dataset-hanoi).

To call the API yourself, copy `.env.example` to `.env`, add a `GEMINI_API_KEY`, then:

```bash
python -m llm_eval.run_eval dev D      # A, B, C (agent) or D
```

<details>
<summary>Files</summary>

| File | Purpose |
| --- | --- |
| `build_testset.py` | Stratified sampling |
| `label_tool.py`, `labeling_guide.md` | Manual labeling |
| `prompts.py`, `parser.py` | Prompts and JSON validation |
| `llm_client.py` | API calls: timeout, retry, rate limit, cache |
| `agent.py` | Agent with lookup tools |
| `run_eval.py` | Run a method on dev or test |
| `metrics.py`, `report.py`, `errors.py` | Metrics, comparison, error table |
| `latency_check.py` | Latency under equal conditions |
| `data/`, `results/` | Sample, labels, predictions and metrics |

</details>

Dataset: [Vietnam Housing Dataset (Hanoi)](https://www.kaggle.com/datasets/ladcva/vietnam-housing-dataset-hanoi) by Le Anh Duc, CC BY-NC-SA 4.0. The listing samples in `data/` and `results/` are derived from it and shared under the same license.

Most of the code was written with an AI assistant, which also helped plan the evaluation. I ran every step and chose all the labels.
