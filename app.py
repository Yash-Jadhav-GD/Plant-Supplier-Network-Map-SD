import streamlit as st
import pandas as pd
import numpy as np
import folium
from streamlit_folium import st_folium

st.set_page_config(page_title="Plant-Supplier Map", layout="wide")
st.title("Plant → Supplier Network Map")

DATA_PATH = r"C:\Users\Yash.jadhav\Downloads\Corrugated Data_24 Jun (2).xlsx"


@st.cache_data
def load_data():
    df = pd.read_excel(DATA_PATH, sheet_name="Supplker-Plant Distance map", header=1)
    df = df.drop(columns=["Unnamed: 0"], errors="ignore")
    for col in ["Plant Lat", "Plant Long", "Supplier city Lat", "Supplier city Long",
                 "Plant Supplier distance (Miles)"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["Plant Lat", "Plant Long", "Supplier city Lat", "Supplier city Long"])
    return df


df = load_data()

# --- Sidebar filters ---
st.sidebar.header("Filters")

plants = sorted(df["Plant Name"].dropna().unique())
selected_plants = st.sidebar.multiselect("Select Plants", plants, default=[])

if selected_plants:
    filtered = df[df["Plant Name"].isin(selected_plants)]
else:
    filtered = df.copy()

spend_min, spend_max = float(filtered["Sum of Spend (USD)"].min()), float(filtered["Sum of Spend (USD)"].max())
if spend_min < spend_max:
    spend_range = st.sidebar.slider(
        "Spend Range (USD)", spend_min, spend_max, (spend_min, spend_max), format="$%,.0f"
    )
    filtered = filtered[
        (filtered["Sum of Spend (USD)"] >= spend_range[0]) &
        (filtered["Sum of Spend (USD)"] <= spend_range[1])
    ]
else:
    st.sidebar.write(f"Spend: ${spend_min:,.0f}")

st.sidebar.metric("Connections shown", len(filtered))
st.sidebar.metric("Total Spend", f"${filtered['Sum of Spend (USD)'].sum():,.0f}")

# --- Legend ---
col1, col2, col3 = st.columns(3)
col1.markdown("🔵 **Plant**")
col2.markdown("🔴 **Supplier** (bubble sized by spend)")
col3.markdown("➡️ **Line** = plant → supplier link (with distance)")

# --- Build folium map ---
if len(filtered):
    mid_lat = filtered[["Plant Lat", "Supplier city Lat"]].values.flatten().mean()
    mid_lon = filtered[["Plant Long", "Supplier city Long"]].values.flatten().mean()
else:
    mid_lat, mid_lon = 39.0, -95.0

m = folium.Map(location=[mid_lat, mid_lon], zoom_start=3, tiles="CartoDB positron")

# --- Layer ordering: lines first, then suppliers, then plants on top ---

# 1) Arc lines with distance labels
for _, row in filtered.iterrows():
    dist = row["Plant Supplier distance (Miles)"]
    dist_label = f"{dist:,.0f} mi" if pd.notna(dist) else "N/A"

    folium.PolyLine(
        locations=[
            [row["Plant Lat"], row["Plant Long"]],
            [row["Supplier city Lat"], row["Supplier city Long"]],
        ],
        color="#5B9BD5",
        weight=1.5,
        opacity=0.5,
        tooltip=f"{row['Plant Name']} → {row['Supplier - Normalized']}<br>"
                f"Distance: {dist_label}<br>"
                f"Spend: ${row['Sum of Spend (USD)']:,.0f}",
    ).add_to(m)

    mid_lat_line = (row["Plant Lat"] + row["Supplier city Lat"]) / 2
    mid_lon_line = (row["Plant Long"] + row["Supplier city Long"]) / 2
    folium.Marker(
        location=[mid_lat_line, mid_lon_line],
        icon=folium.DivIcon(
            html=f'<div style="font-size:9px;color:#333;white-space:nowrap;'
                 f'background:rgba(255,255,255,0.75);padding:1px 3px;'
                 f'border-radius:3px;font-weight:600;">{dist_label}</div>',
            icon_size=(60, 16),
            icon_anchor=(30, 8),
        ),
    ).add_to(m)

# 2) Supplier bubbles (sized by spend)
supplier_agg = (
    filtered.groupby(["Supplier - Normalized", "Supplier city Lat", "Supplier city Long"])["Sum of Spend (USD)"]
    .sum()
    .reset_index()
    .rename(columns={"Sum of Spend (USD)": "TotalSpend"})
)
max_supplier_spend = supplier_agg["TotalSpend"].max() if len(supplier_agg) else 1

for _, row in supplier_agg.iterrows():
    radius = max(5, np.sqrt(row["TotalSpend"] / max_supplier_spend) * 30)
    folium.CircleMarker(
        location=[row["Supplier city Lat"], row["Supplier city Long"]],
        radius=radius,
        color="#E74C3C",
        fill=True,
        fill_color="#E74C3C",
        fill_opacity=0.5,
        weight=1,
        popup=folium.Popup(
            f"<b>{row['Supplier - Normalized']}</b><br>Total Spend: ${row['TotalSpend']:,.0f}",
            max_width=300,
        ),
        tooltip=f"{row['Supplier - Normalized']} — ${row['TotalSpend']:,.0f}",
    ).add_to(m)

# 3) Plant dots on top (always visible above supplier bubbles)
plant_agg = (
    filtered.groupby(["Plant Name", "Plant Lat", "Plant Long"])["Sum of Spend (USD)"]
    .sum()
    .reset_index()
    .rename(columns={"Sum of Spend (USD)": "TotalSpend"})
)

for _, row in plant_agg.iterrows():
    folium.CircleMarker(
        location=[row["Plant Lat"], row["Plant Long"]],
        radius=6,
        color="#FFFFFF",
        fill=True,
        fill_color="#2471A3",
        fill_opacity=1.0,
        weight=2,
        popup=folium.Popup(
            f"<b>{row['Plant Name']}</b><br>Total Spend: ${row['TotalSpend']:,.0f}",
            max_width=300,
        ),
        tooltip=f"{row['Plant Name']} — ${row['TotalSpend']:,.0f}",
        z_index_offset=1000,
    ).add_to(m)

st_folium(m, use_container_width=True, height=650)

# --- Data table ---
with st.expander("View Data Table"):
    st.dataframe(
        filtered[["Plant Name", "Supplier - Normalized", "Supplier City",
                  "Plant Supplier distance (Miles)", "Sum of Spend (USD)"]]
        .sort_values("Sum of Spend (USD)", ascending=False)
        .reset_index(drop=True),
        use_container_width=True,
    )
