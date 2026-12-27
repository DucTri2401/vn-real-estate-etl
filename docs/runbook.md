# Runbook

How to run the pipeline, and what to do when it stops.

## Run order

| Step | Command | Expected last line |
| --- | --- | --- |
| 1. Clean and load MySQL | `python src/main.py` | `Pipeline finished.` |
| 2. Load raw and staging to BigQuery | `python src/load_bigquery.py` | `BigQuery load finished.` |
| 3. Build the star schema | `python src/build_mart.py` | `Mart check passed: 80010 listings, no missing keys.` |
| 4. Check the data | `python src/check_quality.py` | `Data quality: PASS ...` |

Each step replaces its output, so any step can be run again. If a step fails, fix the cause, then run that step and the ones after it.

## When something fails

| Message | Cause | What to do |
| --- | --- | --- |
| `rejected.py and transform.py disagree` | A cleaning rule changed in only one file | Update the matching rule in `explain()` in `src/rejected.py` |
| `Unknown column 'district_code'` | MySQL tables are older than the code | Run `sql/schema.sql` again. It drops and recreates the 5 tables |
| `Thiếu cột ['raw_row']` | The clean file was made by older code | Run step 1 again |
| `Thiếu BQ_PROJECT trong file .env` | Project ID is not set | Add `BQ_PROJECT` to `.env` |
| `Your default credentials were not found` | Not signed in to Google Cloud | Run `gcloud auth application-default login` |
| `Not found: Table ... re_staging` | Sandbox tables expire after 60 days | Run steps 2 to 4 again |
| `File nguồn đã thay đổi: sha256 = ...` | The downloaded reference file is not the one that was reviewed | Do not use the file. Compare it with the pinned release first |

## Reading the quality report

The result is in [`data_quality_report.md`](data_quality_report.md).

- **FAIL**: the data is wrong. Do not use the mart. The exit code is 1.
- **WARN**: the data can be used, but the source may have changed. Look at the rows before changing a limit.

To see rejected rows for one reason:

```sql
SELECT * FROM re_staging.stg_rejected WHERE reason = 'price_too_low' LIMIT 20;
```

## Adding a merged ward

If step 1 lists wards under `unmatched`:

1. Find the resolution that merged or renamed the ward.
2. Add a row to `data/reference/ward_changes.csv` with its number in `source`.
3. Run steps 1 to 4 again.

If no document is found, leave the ward unmatched. Listings are kept with an empty code.
