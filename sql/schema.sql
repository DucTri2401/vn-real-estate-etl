-- Schema for Vietnam real estate ETL project
USE real_estate;

-- Xóa bảng cũ để chạy lại được nhiều lần (bảng con xóa trước)
DROP TABLE IF EXISTS listings;
DROP TABLE IF EXISTS wards;
DROP TABLE IF EXISTS districts;
DROP TABLE IF EXISTS house_types;
DROP TABLE IF EXISTS legal_statuses;

CREATE TABLE districts (
    district_id   INT AUTO_INCREMENT PRIMARY KEY,
    district_name VARCHAR(100) NOT NULL UNIQUE,
    district_code CHAR(3) UNIQUE              -- mã chính thức, NULL nếu không khớp
);

CREATE TABLE wards (
    ward_id     INT AUTO_INCREMENT PRIMARY KEY,
    ward_name   VARCHAR(100) NOT NULL,
    district_id INT NOT NULL,
    ward_code   CHAR(5),                      -- không UNIQUE: phường cũ dùng chung mã với phường mới
    ward_match  VARCHAR(10) NOT NULL,         -- exact, merged, unmatched
    FOREIGN KEY (district_id) REFERENCES districts(district_id),
    UNIQUE (district_id, ward_name)
);

CREATE TABLE house_types (
    house_type_id   INT AUTO_INCREMENT PRIMARY KEY,
    house_type_name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE legal_statuses (
    legal_status_id   INT AUTO_INCREMENT PRIMARY KEY,
    legal_status_name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE listings (
    listing_id      INT AUTO_INCREMENT PRIMARY KEY,
    posted_date     DATE,
    address         VARCHAR(500) NOT NULL,
    ward_id         INT NOT NULL,
    house_type_id   INT NOT NULL,
    legal_status_id INT NOT NULL,
    floors          TINYINT,
    bedrooms        TINYINT,
    area_m2         DECIMAL(8, 2) NOT NULL,
    price_vnd_m2    BIGINT NOT NULL,
    FOREIGN KEY (ward_id)         REFERENCES wards(ward_id),
    FOREIGN KEY (house_type_id)   REFERENCES house_types(house_type_id),
    FOREIGN KEY (legal_status_id) REFERENCES legal_statuses(legal_status_id)
);
