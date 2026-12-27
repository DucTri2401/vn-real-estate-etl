-- Một dòng cho mỗi tình trạng pháp lý. 'Không rõ' nghĩa là tin không ghi.
CREATE OR REPLACE TABLE re_mart.dim_legal_status AS
SELECT DISTINCT
  FARM_FINGERPRINT(legal_status) AS legal_status_key,
  legal_status,
  legal_status != 'Không rõ' AS is_stated
FROM re_staging.stg_listings;
