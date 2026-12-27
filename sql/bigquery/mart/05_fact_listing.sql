-- Mỗi dòng là một tin đăng. raw_row truy ngược về re_raw.listings.
-- Dùng LEFT JOIN: nếu thiếu dimension thì khóa bị NULL và build_mart.py báo lỗi,
-- còn INNER JOIN sẽ làm mất tin mà không ai biết.
CREATE OR REPLACE TABLE re_mart.fact_listing AS
SELECT
  s.raw_row,
  IF(s.posted_date IS NULL, -1, d.date_key) AS date_key,
  l.location_key,
  h.house_type_key,
  g.legal_status_key,
  s.floors,
  s.bedrooms,
  s.area_m2,
  s.price_vnd_m2,
  CAST(ROUND(s.area_m2 * s.price_vnd_m2) AS INT64) AS total_price_vnd
FROM re_staging.stg_listings AS s
LEFT JOIN re_mart.dim_date         AS d ON d.full_date = s.posted_date
LEFT JOIN re_mart.dim_location     AS l ON l.district = s.district AND l.ward = s.ward
LEFT JOIN re_mart.dim_house_type   AS h ON h.house_type = s.house_type
LEFT JOIN re_mart.dim_legal_status AS g ON g.legal_status = s.legal_status;
