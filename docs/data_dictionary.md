# Data dictionary

Three layers in BigQuery. Row counts are from the run on 28 December 2026. `raw_row` is the row position in the Kaggle file, starting at 0. It appears in every listing table, so any value can be traced back to its source.

| Dataset | Table | One row is | Rows |
| --- | --- | --- | ---: |
| `re_raw` | `listings` | one row of the Kaggle file | 82,497 |
| `re_staging` | `stg_listings` | one cleaned listing | 80,010 |
| `re_staging` | `stg_rejected` | one rejected raw row | 2,487 |
| `re_mart` | `fact_listing` | one listing | 80,010 |
| `re_mart` | `dim_location` | one district and ward pair | 293 |
| `re_mart` | `dim_house_type` | one house type | 4 |
| `re_mart` | `dim_legal_status` | one legal status | 4 |
| `re_mart` | `dim_date` | one day, plus one "unknown" row | 368 |

## Raw: `re_raw.listings`

Everything except `raw_row` is STRING and unchanged, so no row is lost at load time because of its type. All columns except `raw_row` can be NULL.

| Column | Type | Original column | Example |
| --- | --- | --- | --- |
| `raw_row` | INT64 | (row position) | `0` |
| `posted_date` | STRING | Ngày | `2020-08-05` |
| `address` | STRING | Địa chỉ | |
| `district` | STRING | Quận | `Quận Cầu Giấy` |
| `ward` | STRING | Huyện | `Phường Nghĩa Đô` |
| `house_type` | STRING | Loại hình nhà ở | `Nhà ngõ, hẻm` |
| `legal_status` | STRING | Giấy tờ pháp lý | `Đã có sổ` |
| `floors` | STRING | Số tầng | `4` |
| `bedrooms` | STRING | Số phòng ngủ | `5 phòng` |
| `area` | STRING | Diện tích | `46 m²` |
| `length` | STRING | Dài | |
| `width` | STRING | Rộng | |
| `price_per_m2` | STRING | Giá/m2 | `86,96 triệu/m²` |

The source file labels wards as `Huyện` (district). The name is corrected here.

## Staging: `re_staging.stg_listings`

| Column | Type | NULL | Meaning |
| --- | --- | --- | --- |
| `raw_row` | INT64 | no | Link to `re_raw.listings` |
| `posted_date` | DATE | yes | Day the listing was posted |
| `address` | STRING | no | Address as written by the seller |
| `district`, `ward` | STRING | no | Names from the listing |
| `house_type` | STRING | no | One of four types |
| `legal_status` | STRING | no | `Không rõ` when the listing does not say |
| `floors` | INT64 | yes | 11 means "more than 10"; values above 11 become NULL |
| `bedrooms` | INT64 | yes | 11 means "more than 10" |
| `area_m2` | FLOAT64 | no | 10 to 1,000 |
| `price_vnd_m2` | INT64 | no | Asking price in VND per m², at least 10 million; the upper limit depends on the house type |
| `district_code` | STRING | yes | Official 3-digit code. Keep as text: leading zeros matter |
| `ward_code` | STRING | yes | Official 5-digit code. A merged ward uses the code of the ward that replaced it |
| `ward_match` | STRING | no | `exact`, `merged` or `unmatched`: how the code was found |

## Staging: `re_staging.stg_rejected`

All raw columns, plus `reason`. A row has one reason: the first rule it fails, in this order.

| `reason` | Rule | Rows |
| --- | --- | ---: |
| `missing_address_or_ward` | Address or ward is empty | 69 |
| `missing_price` | Price is empty | 12 |
| `unreadable_price` | Price is not in `triệu/m²` or `đ/m²` (mostly `tỷ/m²`) | 118 |
| `missing_house_type` | House type is empty | 27 |
| `unknown_house_type` | House type has no price limit | 0 |
| `price_too_low` | Below 10 million VND/m² | 1,016 |
| `price_too_high` | Above the limit of its house type | 164 |
| `missing_or_unreadable_area` | Area is empty or not in m² | 0 |
| `area_out_of_range` | Outside 10 to 1,000 m² | 26 |
| `duplicate` | Same cleaned values as an earlier row | 1,055 |

## Mart: `re_mart.fact_listing`

| Column | Type | Meaning |
| --- | --- | --- |
| `raw_row` | INT64 | Listing ID, link to the raw row |
| `date_key` | INT64 | `dim_date`, for example `20200805`; `-1` when the date is missing |
| `location_key` | INT64 | `dim_location` |
| `house_type_key` | INT64 | `dim_house_type` |
| `legal_status_key` | INT64 | `dim_legal_status` |
| `floors`, `bedrooms` | INT64 | Same as staging, can be NULL |
| `area_m2` | FLOAT64 | Area |
| `price_vnd_m2` | INT64 | Asking price per m². Average it, never sum it |
| `total_price_vnd` | INT64 | `area_m2 × price_vnd_m2`, rounded. Calculated, not from the source |

## Mart: dimensions

Location, house type and legal status keys are `FARM_FINGERPRINT` hashes of the names, so they stay the same after a rebuild.

| Table | Column | Meaning |
| --- | --- | --- |
| `dim_location` | `location_key` | Key, from district and ward name |
| | `district_code`, `district` | Official code and name |
| | `ward_code`, `ward`, `ward_match` | Same as staging. Group by `ward_code` to count merged wards with their new ward |
| `dim_house_type` | `house_type_key`, `house_type` | Key and Vietnamese name |
| | `house_type_en` | English name |
| `dim_legal_status` | `legal_status_key`, `legal_status` | Key and Vietnamese name |
| | `is_stated` | FALSE when the listing does not say (`Không rõ`) |
| `dim_date` | `date_key`, `full_date` | Key and calendar day |
| | `year`, `month`, `year_month` | `year_month` looks like `2020-08` |

## Known limits

- Prices are asking prices, not transaction prices.
- One ward (Ngô Thì Nhậm, 43 listings) was split in two in 2020. It is mapped to the ward that took most residents.
- A matched code means the ward name is official, not that the seller picked the right ward.
