import pandas as pd

from admin_units import enrich
from load import get_engine, load
from rejected import find_rejected, print_rejected_report
from transform import transform

RAW_PATH = "data/raw/VN_housing_dataset.csv"
CLEAN_PATH = "data/clean/housing_clean.csv"
REJECTED_PATH = "data/clean/rejected.csv"


def main():
    raw = pd.read_csv(RAW_PATH)                                  # Extract
    clean = transform(raw)                                       # Transform
    rejected = find_rejected(raw, clean)                         # Trước enrich: cần index gốc
    print_rejected_report(raw, clean, rejected)
    rejected.to_csv(REJECTED_PATH, index=False, encoding="utf-8")
    clean.insert(0, "raw_row", clean.index)                      # Để truy ngược về dòng gốc
    clean = enrich(clean)                                        # Nguồn thứ hai: mã hành chính
    clean.to_csv(CLEAN_PATH, index=False, encoding="utf-8")
    load(clean, get_engine())                                    # Load
    print("Pipeline finished.")


if __name__ == "__main__":
    main()
