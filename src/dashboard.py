import altair as alt
import pandas as pd
import streamlit as st

from load import get_engine

st.set_page_config(page_title="Hanoi Housing Prices", layout="wide")

QUERY = """
SELECT l.price_vnd_m2 / 1000000 AS price_m,
       l.area_m2,
       d.district_name      AS district,
       h.house_type_name    AS house_type,
       s.legal_status_name  AS legal_status
FROM listings l
JOIN wards w          ON l.ward_id = w.ward_id
JOIN districts d      ON w.district_id = d.district_id
JOIN house_types h    ON l.house_type_id = h.house_type_id
JOIN legal_statuses s ON l.legal_status_id = s.legal_status_id
"""


@st.cache_data
def load_data():
    return pd.read_sql(QUERY, get_engine())


df = load_data()

st.title("Giá nhà ở Hà Nội – tin đăng 2019–2020")
st.caption("Nguồn: Vietnam Housing Dataset (Hanoi), Kaggle · 80.010 tin đăng sau khi làm sạch")

# Bộ lọc
all_types = sorted(df["house_type"].unique())
types = st.sidebar.multiselect("Loại nhà", all_types, default=all_types)
view = df[df["house_type"].isin(types)]
if view.empty:
    st.warning("Hãy chọn ít nhất một loại nhà.")
    st.stop()

# Chỉ số tổng quan
c1, c2, c3 = st.columns(3)
c1.metric("Số tin đăng", f"{len(view):,}")
c2.metric("Giá/m² trung vị", f"{view['price_m'].median():.1f} triệu")
c3.metric("Diện tích trung vị", f"{view['area_m2'].median():.0f} m²")

# Biểu đồ 1: giá theo quận
st.subheader("Giá/m² trung vị theo quận (quận có ≥ 100 tin)")
by_district = view.groupby("district")["price_m"].agg(["median", "count"]).reset_index()
by_district = by_district[by_district["count"] >= 100]
st.altair_chart(
    alt.Chart(by_district).mark_bar().encode(
        x=alt.X("median:Q", title="Triệu VNĐ/m²"),
        y=alt.Y("district:N", sort="-x", title=None),
        tooltip=["district", alt.Tooltip("median:Q", format=".1f"), "count"],
    )
)

# Biểu đồ 2: giá theo pháp lý
st.subheader("Giá/m² trung vị theo tình trạng pháp lý")
by_legal = view.groupby("legal_status")["price_m"].agg(["median", "count"]).reset_index()
st.altair_chart(
    alt.Chart(by_legal).mark_bar().encode(
        x=alt.X("median:Q", title="Triệu VNĐ/m²"),
        y=alt.Y("legal_status:N", sort="-x", title=None),
        tooltip=["legal_status", alt.Tooltip("median:Q", format=".1f"), "count"],
    )
)