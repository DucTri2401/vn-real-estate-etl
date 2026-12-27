-- Một dòng cho mỗi cặp (quận, phường) như trong tin đăng.
-- Gom theo ward_code nếu muốn tính phường đã sáp nhập chung với phường mới.
CREATE OR REPLACE TABLE re_mart.dim_location AS
SELECT DISTINCT
  FARM_FINGERPRINT(CONCAT(district, '|', ward)) AS location_key,
  district_code,
  district,
  ward_code,
  ward,
  ward_match
FROM re_staging.stg_listings;
