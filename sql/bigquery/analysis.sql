-- Chạy lại các câu trong sql/analysis.sql trên star schema, thêm trung vị.
-- avg_price phải trùng với kết quả MySQL. Giá tính bằng triệu VND/m2.

-- Q1: Top 10 quận có giá trung bình cao nhất (từ 100 tin trở lên)
-- PERCENTILE_CONT là hàm cửa sổ, nên tính trung vị cho từng dòng trước rồi mới gom theo quận
WITH listings AS (
  SELECT
    l.district,
    f.price_vnd_m2,
    PERCENTILE_CONT(f.price_vnd_m2, 0.5) OVER (PARTITION BY l.district) AS median_vnd_m2
  FROM re_mart.fact_listing AS f
  JOIN re_mart.dim_location AS l ON l.location_key = f.location_key
)
SELECT
  district,
  COUNT(*) AS listings,
  ROUND(AVG(price_vnd_m2) / 1e6, 1) AS avg_price,
  ROUND(ANY_VALUE(median_vnd_m2) / 1e6, 1) AS median_price
FROM listings
GROUP BY district
HAVING COUNT(*) >= 100
ORDER BY avg_price DESC
LIMIT 10;

-- Q2: Giá theo loại nhà. weighted_avg_price = tổng tiền / tổng diện tích
SELECT
  h.house_type_en,
  COUNT(*) AS listings,
  ROUND(AVG(f.price_vnd_m2) / 1e6, 1) AS avg_price,
  ROUND(SUM(f.total_price_vnd) / SUM(f.area_m2) / 1e6, 1) AS weighted_avg_price
FROM re_mart.fact_listing AS f
JOIN re_mart.dim_house_type AS h ON h.house_type_key = f.house_type_key
GROUP BY h.house_type_en
ORDER BY avg_price DESC;

-- Q3: Giá theo tình trạng pháp lý
SELECT
  g.legal_status,
  COUNT(*) AS listings,
  ROUND(AVG(f.price_vnd_m2) / 1e6, 1) AS avg_price,
  ROUND(SUM(f.total_price_vnd) / SUM(f.area_m2) / 1e6, 1) AS weighted_avg_price
FROM re_mart.fact_listing AS f
JOIN re_mart.dim_legal_status AS g ON g.legal_status_key = f.legal_status_key
GROUP BY g.legal_status
ORDER BY avg_price DESC;

-- Q4: Số tin và giá theo tháng. LEFT JOIN từ dim_date để tháng không có tin vẫn hiện 0
SELECT
  d.year_month,
  COUNT(f.raw_row) AS listings,
  ROUND(AVG(f.price_vnd_m2) / 1e6, 1) AS avg_price
FROM re_mart.dim_date AS d
LEFT JOIN re_mart.fact_listing AS f ON f.date_key = d.date_key
WHERE d.date_key != -1
GROUP BY d.year_month
ORDER BY d.year_month;

-- Q5: Giá theo số tầng (11 = nhiều hơn 10)
SELECT
  floors,
  COUNT(*) AS listings,
  ROUND(AVG(price_vnd_m2) / 1e6, 1) AS avg_price,
  ROUND(AVG(area_m2), 1) AS avg_area
FROM re_mart.fact_listing
WHERE floors IS NOT NULL
GROUP BY floors
ORDER BY floors;

-- Q6 (mới): Phường đắt nhất mỗi quận, theo mã chính thức nên phường sáp nhập được gộp lại
WITH ward_prices AS (
  SELECT
    l.district,
    l.ward_code,
    COUNT(*) AS listings,
    ROUND(AVG(f.price_vnd_m2) / 1e6, 1) AS avg_price
  FROM re_mart.fact_listing AS f
  JOIN re_mart.dim_location AS l ON l.location_key = f.location_key
  GROUP BY l.district, l.ward_code
  HAVING COUNT(*) >= 30
),
ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY district ORDER BY avg_price DESC, ward_code) AS price_rank
  FROM ward_prices
)
SELECT r.district, l.ward, r.ward_code, r.listings, r.avg_price
FROM ranked AS r
JOIN re_mart.dim_location AS l ON l.ward_code = r.ward_code AND l.ward_match = 'exact'
WHERE r.price_rank = 1
ORDER BY r.avg_price DESC;
