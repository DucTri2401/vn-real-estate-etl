"""Phần 3: gán nhãn từng tin trong Terminal. Tự lưu sau mỗi tin, tắt đi mở lại sẽ làm tiếp.

    python -m llm_eval.label_tool dev       # 30 tin, làm trước để chốt quy tắc
    python -m llm_eval.label_tool test      # 200 tin
    python -m llm_eval.label_tool relabel   # gán lại 30 tin test sau vài ngày
    python -m llm_eval.label_tool dev 31342 # sửa riêng một tin theo mã
"""
import sys
import time
from datetime import datetime

import pandas as pd

from llm_eval.build_testset import OUT_DIR, SEED, parse_length
from llm_eval.context import GROUP, build_context, load_listings
from src.transform import parse_area

# Phím: (nhãn, lý do). Nhãn trống nghĩa là không chắc.
CHOICES = {
    "0": ("0", "normal"),
    "1": ("1", "price_too_low"),
    "2": ("1", "price_too_high"),
    "3": ("1", "area_wrong"),
    "4": ("1", "other"),
    "?": ("", "unsure"),
}
MENU = ("0=bình thường | 1=giá quá thấp | 2=giá quá cao | 3=diện tích sai | "
        "4=bất thường khác | ?=không chắc | b=quay lại | q=lưu và thoát")
UNIT_TO_MILLION = {"triệu/m²": 1, "tỷ/m²": 1000}


def price_in_million(value):
    """Quy đổi cả 3 đơn vị về triệu/m². Khác parse_price: có xử lý 'tỷ/m²'."""
    number, unit = str(value).strip().split(maxsplit=1)
    if unit == "đ/m²":
        return float(number.replace(".", "")) / 1e6
    return float(number.replace(",", ".")) * UNIT_TO_MILLION[unit]


def format_money(million):
    if million >= 1000:
        return f"{million / 1000:,.2f} tỷ"
    if million >= 1:
        return f"{million:,.1f} triệu"
    return f"{million * 1e6:,.0f} đồng"


def show(row, context):
    """In một tin kèm các con số tính sẵn để dễ xét."""
    price = price_in_million(row["Giá/m2"])
    area = parse_area(row["Diện tích"])
    length, width = parse_length(row["Dài"]), parse_length(row["Rộng"])

    print("Địa chỉ      :", row["Địa chỉ"])
    print("Loại nhà     :", row["Loại hình nhà ở"])
    for col in ("Giấy tờ pháp lý", "Số tầng", "Số phòng ngủ"):
        print(f"{col:<13}:", row[col] if pd.notna(row[col]) else "(trống)")
    print("Diện tích    :", row["Diện tích"])
    if length and width:
        print(f"Dài × Rộng   : {length:g} × {width:g} = {length * width:.1f} m²")
    print(f"Giá/m²       : {row['Giá/m2']}  (= {format_money(price)}/m²)")
    print(f"TỔNG GIÁ     : {format_money(price * area)}")
    if length and width:
        print(f"Giá/m² nếu diện tích = Dài × Rộng: {format_money(price * area / (length * width))}")
    key = tuple(row[c] for c in GROUP)
    if key in context.index:
        c = context.loc[key]
        print(f"Tham khảo    : cùng quận + loại nhà, {c['n']:.0f} tin")
        print(f"  Giá/m²     : p10 {c['p10']:g} | trung vị {c['median']:g} | p90 {c['p90']:g} triệu/m²")
        print(f"  Diện tích  : p1 {c['area_p1']:g} | trung vị {c['area_median']:g} | "
              f"p99 {c['area_p99']:g} m²")


def load_labels(path):
    if not path.exists():
        return {}
    saved = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    return {int(r["row_id"]): r for r in saved.to_dict("records")}


def save_labels(labels, path):
    pd.DataFrame(labels.values()).to_csv(path, index=False, encoding="utf-8-sig")


def pick_rows(mode, listings):
    if mode in ("dev", "test"):
        return listings[listings["split"] == mode]
    return listings[listings["split"] == "test"].sample(n=30, random_state=SEED + 1)


def main():
    mode = sys.argv[1] if len(sys.argv) in (2, 3) else ""
    if mode not in ("dev", "test", "relabel"):
        sys.exit(__doc__)

    listings = load_listings()
    rows = pick_rows(mode, listings)
    path = OUT_DIR / f"labels_{mode}.csv"
    labels = load_labels(path)
    ids = list(rows.index)
    if len(sys.argv) == 3:  # chỉ sửa một tin
        ids = [i for i in ids if str(i) == sys.argv[2]]
        if not ids:
            sys.exit(f"Không có mã {sys.argv[2]} trong tập {mode}")
        print("Nhãn hiện tại:", labels.get(ids[0], "(chưa có)"))
    context = build_context(listings.index)

    pos = 0 if len(sys.argv) == 3 else next((i for i, row_id in enumerate(ids) if row_id not in labels), len(ids))
    while pos < len(ids):
        row_id = ids[pos]
        print(f"\n{'=' * 78}\n[{mode}] Tin {pos + 1}/{len(ids)}   mã {row_id}\n")
        show(rows.loc[row_id], context)
        print("\n" + MENU)
        start = time.perf_counter()
        answer = input("Chọn (có thể thêm ghi chú, VD: 2 thừa số 0): ").strip()
        key, _, note = answer.partition(" ")
        key = key.lower()

        if key == "q":
            break
        if key == "b":
            pos = max(pos - 1, 0)
            continue
        if key not in CHOICES:
            print(">>> Không hiểu lựa chọn, hãy nhập lại.")
            continue

        label, reason = CHOICES[key]
        labels[row_id] = {
            "row_id": row_id, "label": label, "reason": reason, "note": note.strip(),
            "seconds": round(time.perf_counter() - start, 1),
            "labeled_at": datetime.now().isoformat(timespec="seconds"),
        }
        save_labels(labels, path)
        pos += 1

    print(f"\nĐã gán {len(labels)}/{len(rows)} tin, lưu tại {path}")


if __name__ == "__main__":
    main()
