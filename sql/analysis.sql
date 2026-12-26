-- Q1: Top 10 quận có giá/m² trung bình cao nhất (chỉ xét quận có từ 100 tin trở lên)
SELECT d.district_name,
       COUNT(*) AS listings,
       ROUND(AVG(l.price_vnd_m2) / 1000000, 1) AS avg_price_million_per_m2
FROM listings l
JOIN wards w     ON l.ward_id = w.ward_id
JOIN districts d ON w.district_id = d.district_id
GROUP BY d.district_name
HAVING COUNT(*) >= 100
ORDER BY avg_price_million_per_m2 DESC
LIMIT 10;

-- Q2: Giá/m² theo loại nhà
SELECT h.house_type_name,
       COUNT(*) AS listings,
       ROUND(AVG(l.price_vnd_m2) / 1000000, 1) AS avg_price,
       ROUND(SUM(l.price_vnd_m2 * l.area_m2) / SUM(l.area_m2) / 1000000, 1) AS weighted_avg_price
FROM listings l
JOIN house_types h ON l.house_type_id = h.house_type_id
GROUP BY h.house_type_name
ORDER BY avg_price DESC;

-- Q3: Giá/m² theo tình trạng pháp lý
SELECT s.legal_status_name,
       COUNT(*) AS listings,
       ROUND(AVG(l.price_vnd_m2) / 1000000, 1) AS avg_price,
       ROUND(SUM(l.price_vnd_m2 * l.area_m2) / SUM(l.area_m2) / 1000000, 1) AS weighted_avg_price
FROM listings l
JOIN legal_statuses s ON l.legal_status_id = s.legal_status_id
GROUP BY s.legal_status_name
ORDER BY avg_price DESC;

-- Q4: Số tin đăng và giá/m² trung bình theo tháng
SELECT DATE_FORMAT(posted_date, '%Y-%m') AS month,
       COUNT(*) AS listings,
       ROUND(AVG(price_vnd_m2) / 1000000, 1) AS avg_price
FROM listings
WHERE posted_date IS NOT NULL
GROUP BY month
ORDER BY month;

-- Q5: Giá/m² theo số tầng (chỉ các tin có ghi số tầng; 11 = "nhiều hơn 10")
SELECT floors,
       COUNT(*) AS listings,
       ROUND(AVG(price_vnd_m2) / 1000000, 1) AS avg_price,
       ROUND(AVG(area_m2), 1) AS avg_area
FROM listings
WHERE floors IS NOT NULL
GROUP BY floors
ORDER BY floors;