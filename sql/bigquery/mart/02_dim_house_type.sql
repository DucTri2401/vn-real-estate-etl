-- Một dòng cho mỗi loại nhà. Loại mới chưa có tên tiếng Anh sẽ giữ tên gốc.
CREATE OR REPLACE TABLE re_mart.dim_house_type AS
SELECT DISTINCT
  FARM_FINGERPRINT(house_type) AS house_type_key,
  house_type,
  CASE house_type
    WHEN 'Nhà ngõ, hẻm'         THEN 'Alley house'
    WHEN 'Nhà mặt phố, mặt tiền' THEN 'Street-front house'
    WHEN 'Nhà phố liền kề'      THEN 'Townhouse'
    WHEN 'Nhà biệt thự'         THEN 'Villa'
    ELSE house_type
  END AS house_type_en
FROM re_staging.stg_listings;
