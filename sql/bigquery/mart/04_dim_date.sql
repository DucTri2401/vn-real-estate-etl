-- Một dòng cho mỗi ngày từ tin đầu tiên đến tin cuối, kể cả ngày không có tin nào.
-- date_key = -1 dành cho tin không có ngày đăng.
CREATE OR REPLACE TABLE re_mart.dim_date AS
WITH bounds AS (
  SELECT MIN(posted_date) AS first_date, MAX(posted_date) AS last_date
  FROM re_staging.stg_listings
)
SELECT
  CAST(FORMAT_DATE('%Y%m%d', day) AS INT64) AS date_key,
  day AS full_date,
  EXTRACT(YEAR FROM day) AS year,
  EXTRACT(MONTH FROM day) AS month,
  FORMAT_DATE('%Y-%m', day) AS year_month
FROM bounds, UNNEST(GENERATE_DATE_ARRAY(first_date, last_date)) AS day
UNION ALL
SELECT -1, CAST(NULL AS DATE), CAST(NULL AS INT64), CAST(NULL AS INT64), 'unknown';
