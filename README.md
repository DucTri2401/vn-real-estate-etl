# Vietnam Real Estate ETL Pipeline

[![tests](https://github.com/DucTri2401/vn-real-estate-etl/actions/workflows/tests.yml/badge.svg)](https://github.com/DucTri2401/vn-real-estate-etl/actions/workflows/tests.yml)

An end-to-end data pipeline that cleans **82,497 raw Hanoi housing listings** (2019–2020), adds official ward codes from a second source, and serves them from a **MySQL** database with a **Streamlit** dashboard and a **BigQuery** star schema for analysis.

![Dashboard](docs/dashboard.png)

## Highlights

| | |
| --- | --- |
| Raw listings | 82,497 rows × 13 columns |
| Clean listings | **80,010 (97% kept)** |
| Rejected | 2,487 rows, each saved with a reason: 1,337 price or house type · 1,055 duplicates · 69 missing address · 26 outlier areas |
| Second source | Every listing has an official ward code: 79,889 matched by name, 121 through a table of merged wards |
| Data quality | 17 automated checks in BigQuery, [PASS / WARN / FAIL report](docs/data_quality_report.md) |
| Tests | 140 tests, run on every pull request with GitHub Actions |
| Re-runnable | Every step replaces its output, so running it twice does not duplicate data |

## Architecture

```mermaid
flowchart LR
    subgraph sources [Sources]
        kaggle[Kaggle CSV<br/>82,497 listings]
        codes[Official ward codes<br/>579 Hanoi wards]
    end
    subgraph python [Python]
        clean[Clean, reject<br/>and match codes]
    end
    subgraph bq [BigQuery]
        raw[(re_raw)]
        staging[(re_staging<br/>clean + rejected)]
        mart[(re_mart<br/>star schema)]
        checks{17 quality<br/>checks}
    end
    mysql[(MySQL<br/>5 tables)]
    dashboard[Streamlit dashboard]
    analysis[SQL analysis]
    llm[LLM evaluation]

    kaggle --> clean
    codes --> clean
    kaggle --> raw
    clean --> staging
    clean --> mysql
    staging --> mart
    raw -.-> checks
    staging -.-> checks
    mart -.-> checks
    mysql --> dashboard
    mart --> analysis
    kaggle --> llm
```

| Layer | Purpose |
| --- | --- |
| `re_raw` | Untouched copy of the source, all text. Any cleaned or rejected value can be compared with the original |
| `re_staging` | Typed and cleaned listings, plus rejected rows with a reason |
| `re_mart` | Star schema for analysis: one row per listing and four dimensions |
| MySQL | Normalized tables behind the dashboard |

At 80,000 rows MySQL alone would be enough. BigQuery is here to keep analysis separate from the application database, and to practice cloud warehousing.

More: [data dictionary](docs/data_dictionary.md) · [runbook](docs/runbook.md) · [reference data](data/reference/README.md)

## Data cleaning decisions

**Prices came in 3 units with 2 different number formats:**

| Unit | Rows | Format | Handling |
| --- | --- | --- | --- |
| `triệu/m²` | 81,626 | comma = decimal (`86,96`) | replace `,` with `.`, × 1,000,000 |
| `đ/m²` | 740 | dot = thousands (`115.000.000`) | remove `.` |
| `tỷ/m²` | 118 | unrealistic (likely total price entered as price/m²) | dropped |

> Removing the comma instead of converting it would silently make prices 100× too large — caught by unit tests.

**Outlier thresholds are set per house type, not with IQR.** IQR would cut everything above ~167 million VND/m², removing many genuine street-front houses in central districts.

| House type | Top 1% starts at (million VND/m²) | Upper limit |
| --- | --- | --- |
| Alley house (ngõ, hẻm) | 206 | 300 |
| Townhouse (liền kề) | 257 | 400 |
| Villa (biệt thự) | 360 | 500 |
| Street-front (mặt phố) | 547 | 1,000 |

Lower limit: 10 million VND/m² for all types (values below were junk such as `1 đ/m²`).

**Other decisions**
- `Diện tích` uses a **dot** as decimal (`52.8 m²`) — the opposite of the price column, so each column was checked separately.
- Area kept within 10–1,000 m² (values like 2 m² and 111,411 m² removed).
- `Dài` / `Rộng` dropped (76% / 57% missing; `Diện tích` already has 0% missing).
- `Giấy tờ pháp lý` missing (35%) filled with `"Không rõ"` instead of dropping rows.
- Bad values in secondary columns (e.g. 45-floor alley houses) are set to `NULL` rather than dropping the whole row; `"nhiều hơn 10"` is encoded as `11`.

## Star schema (BigQuery)

![Star schema tables and district prices in BigQuery](docs/bigquery_mart.png)

- **Grain:** one row per listing in `fact_listing`. `raw_row` links back to the raw file.
- **Dimensions:** `dim_location`, `dim_house_type`, `dim_legal_status`, `dim_date`.
- **Keys** are hashes of the names, so they stay the same after every rebuild.
- **Same results as MySQL:** the price queries in [`sql/bigquery/analysis.sql`](sql/bigquery/analysis.sql) give the same averages, for example 256.7 million VND/m² in Hoàn Kiếm.

## Data model (MySQL)

Three ward names exist in two different districts (*Phường Minh Khai, Phường Quang Trung, Xã Kim Chung*), so a ward is identified by **(district, ward)**, enforced with `UNIQUE (district_id, ward_name)`.

```mermaid
erDiagram
    districts ||--o{ wards : "has"
    wards ||--o{ listings : "has"
    house_types ||--o{ listings : "classifies"
    legal_statuses ||--o{ listings : "classifies"

    districts {
        int district_id PK
        varchar district_name UK
        char district_code UK
    }
    wards {
        int ward_id PK
        varchar ward_name
        int district_id FK
        char ward_code
        varchar ward_match
    }
    house_types {
        int house_type_id PK
        varchar house_type_name UK
    }
    legal_statuses {
        int legal_status_id PK
        varchar legal_status_name UK
    }
    listings {
        int listing_id PK
        date posted_date
        varchar address
        int ward_id FK
        int house_type_id FK
        int legal_status_id FK
        tinyint floors "nullable"
        tinyint bedrooms "nullable"
        decimal area_m2
        bigint price_vnd_m2
    }
```

## Key findings

Queries in [`sql/analysis.sql`](sql/analysis.sql). SQL uses averages; the dashboard uses medians.

1. **Location drives price.** Hoàn Kiếm averages **256.7 million VND/m²**, ~3.1× Hoàng Mai and Long Biên (82.9). Its median is only ~170, showing a few very expensive listings pull the average up — which is why the dashboard reports medians.
2. **Street-front houses cost ~61% more** than alley houses (144.7 vs 89.6 million VND/m²). Alley houses make up 76% of listings.
3. **Legal status matters.** "Pending certificate" and "other papers" listings are **28–31% cheaper** than "has certificate". Listings with *unknown* status price almost the same as "has certificate" (101.1 vs 102.6), supporting the decision to keep them.
4. **More floors, higher price/m²** (92.7 at 4 floors → 304.2 at 10), but floors are only known for 44% of listings, groups above 7 floors are small, and tall houses are often street-front — this is correlation, not causation.

## LLM evaluation

[`llm_eval/`](llm_eval/README.md) tests whether an LLM finds wrong prices and areas better than the rule-based filter in this pipeline, using 200 hand-labeled listings.

| Method | Precision | Recall | Cost per 1,000 listings |
| --- | --- | --- | --- |
| Rules | 98.6% | 70.9% | $0 |
| LLM with reference data | 89.9% | 95.1% | $0.37 |
| Hybrid (LLM on suspicious listings only) | 91.4% | 93.2% | $0.03 |

Most of the LLM's gain is on judgment calls. On clear errors it was not measurably better than the rules. [Full results and limitations](llm_eval/README.md)

## Limitations

- **90% of listings were posted in June–July 2020**, so the data **cannot show price trends over time**.
- Asking prices from listings, not transaction prices.
- Administrative boundaries are from 2020–2021, before Vietnam's 2025 reorganization.
- One ward that was split in 2020 (43 listings) has an approximate code.
- The source is a fixed file, so there is no scheduled run and no freshness check. Every load is a full reload.
- BigQuery runs in the free sandbox: tables expire after 60 days and are rebuilt with two commands.

## Project structure

```
├── data/raw/            # Kaggle CSV (not committed)
├── data/clean/          # clean and rejected CSV (not committed)
├── data/reference/      # official ward codes and merged wards
├── docs/                # data dictionary, runbook, quality report, screenshots
├── notebooks/01_explore.ipynb   # exploration & cleaning decisions
├── sql/
│   ├── schema.sql, analysis.sql      # MySQL tables and queries
│   └── bigquery/                     # star schema and queries
├── llm_eval/            # LLM vs. rules evaluation
├── tests/               # pipeline tests
└── src/
    ├── fetch_admin_units.py  # download official ward codes
    ├── transform.py          # cleaning functions
    ├── rejected.py           # reason for every rejected row
    ├── admin_units.py        # match listings with ward codes
    ├── load.py               # load into MySQL
    ├── main.py               # run cleaning + MySQL load
    ├── load_bigquery.py      # load raw and staging into BigQuery
    ├── build_mart.py         # build the star schema
    ├── check_quality.py      # data quality checks
    └── dashboard.py          # Streamlit dashboard
```

## How to run

1. Install: `python -m venv .venv`, activate it, then `pip install -r requirements-dev.txt`
2. Download `VN_housing_dataset.csv` from [Kaggle](https://www.kaggle.com/datasets/ladcva/vietnam-housing-dataset-hanoi) into `data/raw/`
3. In MySQL: `CREATE DATABASE real_estate;` then run `sql/schema.sql`
4. Copy `.env.example` to `.env` and fill in your MySQL password
5. Run tests: `python -m pytest -q`
6. Run pipeline: `python src/main.py`
7. Dashboard: `streamlit run src/dashboard.py`

BigQuery (optional, free sandbox):

1. Create a Google Cloud project and set `BQ_PROJECT` in `.env`
2. Install the [gcloud CLI](https://cloud.google.com/sdk/docs/install) and run `gcloud auth application-default login`. No key file is needed
3. `python src/load_bigquery.py`
4. `python src/build_mart.py`
5. `python src/check_quality.py`

If a step stops, see the [runbook](docs/runbook.md).

![Filtered dashboard](docs/dashboard_filtered.png)

## Tech stack

Python · pandas · SQLAlchemy · MySQL 8 · BigQuery · Streamlit · Altair · pytest · GitHub Actions

## Credits

Dataset: [Vietnam Housing Dataset (Hanoi)](https://www.kaggle.com/datasets/ladcva/vietnam-housing-dataset-hanoi) by Le Anh Duc, CC BY-NC-SA 4.0. Ward codes: [vietnamese-provinces-database](https://github.com/thanglequoc/vietnamese-provinces-database), MIT. Code: MIT.