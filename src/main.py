import pandas as pd

from admin_units import enrich
from load import get_engine, load
from transform import transform

RAW_PATH = "data/raw/VN_housing_dataset.csv"
CLEAN_PATH = "data/clean/housing_clean.csv"


def main():
    raw = pd.read_csv(RAW_PATH)                                  # Extract
    clean = transform(raw)                                       # Transform
    clean = enrich(clean)                                        # Nguồn thứ hai: mã hành chính
    clean.to_csv(CLEAN_PATH, index=False, encoding="utf-8")
    load(clean, get_engine())                                    # Load
    print("Pipeline finished.")


if __name__ == "__main__":
    main()
