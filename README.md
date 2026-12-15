# vn-real-estate-etl

ETL pipeline for Vietnam real estate data (Python + MySQL).

## Data model

```mermaid
erDiagram
    districts ||--o{ wards : "có"
    wards ||--o{ listings : "có"
    house_types ||--o{ listings : "phân loại"
    legal_statuses ||--o{ listings : "phân loại"

    districts {
        int district_id PK
        varchar district_name UK
    }
    wards {
        int ward_id PK
        varchar ward_name
        int district_id FK
    }
    house_types {
        int house_type_id PK
        varchar house_type_name UK
    }
    legal_statuses {
        int legal_status_id PK
        varchar legal_status_name UK
    }
    listings {
        int listing_id PK
        date posted_date
        varchar address
        int ward_id FK
        int house_type_id FK
        int legal_status_id FK
        tinyint floors "nullable"
        tinyint bedrooms "nullable"
        decimal area_m2
        bigint price_vnd_m2
    }
```
