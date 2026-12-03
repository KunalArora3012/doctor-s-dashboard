import streamlit as st
import pandas as pd
import plotly.express as px
from backend import (
    load_patients, safe_data, kpis, original_dashboard_charts,
    statistical_charts, data_quality
)

st.set_page_config(page_title="MediPulse | Doctors Analytics", page_icon="✚",
                   layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');
:root { --bg:#070B14; --panel:#101827; --cyan:#00F5D4; --blue:#00BBF9; --pink:#F15BB5; --purple:#9B5DE5; }
html, body, [data-testid="stAppViewContainer"] { background:var(--bg); color:#E8F1FF; font-family:'Manrope',sans-serif; }
[data-testid="stHeader"] { background:rgba(7,11,20,.92); }
[data-testid="stSidebar"] { background:linear-gradient(180deg,#101827 0%,#090F1B 100%); border-right:1px solid #1D2A40; }
[data-testid="stMetric"] { background:linear-gradient(145deg,#111D2E,#0B1321); border:1px solid #20334A; padding:17px 18px; border-radius:15px; box-shadow:0 0 18px rgba(0,245,212,.05); }
[data-testid="stMetricLabel"] { color:#93A9C5 !important; font-size:.78rem; }
[data-testid="stMetricValue"] { color:#00F5D4 !important; font-family:'DM Mono',monospace; }
h1,h2,h3 { color:#F3F7FF !important; letter-spacing:-.03em; }
p, label, .stMarkdown { color:#B9C8DC; }
div[data-testid="stTabs"] button { color:#AFC2DA; }
div[data-testid="stTabs"] button[aria-selected="true"] { color:#00F5D4; border-bottom-color:#00F5D4; }
.stSelectbox div[data-baseweb="select"], .stMultiSelect div[data-baseweb="select"] { background:#101827; }
.stButton button { background:linear-gradient(90deg,#00BBF9,#00F5D4); color:#06111D; border:0; border-radius:9px; font-weight:800; }
.hero { padding:25px 28px; border-radius:20px; border:1px solid #1D3B4D; background:radial-gradient(circle at 85% 20%,rgba(0,245,212,.14),transparent 30%),linear-gradient(115deg,#101B2D,#0B1220); margin-bottom:22px; }
.eyebrow { color:#00F5D4; font-family:'DM Mono',monospace; font-size:12px; letter-spacing:2px; }
.hero h1 { margin:5px 0 4px; font-size:35px; }
.hero p { margin:0; color:#9FB2CA; }
.section-tag { color:#00BBF9; font-family:'DM Mono',monospace; font-size:12px; letter-spacing:1.5px; text-transform:uppercase; }
.small-note { color:#7890AC; font-size:12px; }
div[data-testid="stPlotlyChart"] { border:1px solid #1C2B40; border-radius:15px; background:rgba(13,22,37,.45); padding:5px; }
</style>
""", unsafe_allow_html=True)

@st.cache_data(show_spinner="Connecting to hospital database…")
def get_data():
    return load_patients()

try:
    raw = get_data()
except Exception as exc:
    st.error(f"Could not load the hospital database: {exc}")
    st.info("Place the supplied database at `data/hims.db` and restart the app.")
    st.stop()

st.sidebar.markdown("## ✚ MEDIPULSE")
st.sidebar.caption("DOCTORS ANALYTICS SUITE")
st.sidebar.markdown("---")
section = st.sidebar.radio("WORKSPACE", ["Overview", "Doctors Dashboard", "Statistical EDA", "Data Quality"])
st.sidebar.markdown("---")
st.sidebar.markdown("**DATA CONTROLS**")
filtered = raw.copy()
if "department" in raw:
    departments = sorted(raw["department"].dropna().astype(str).unique())
    chosen_depts = st.sidebar.multiselect("Department", departments, default=departments)
    if chosen_depts:
        filtered = filtered[filtered["department"].astype(str).isin(chosen_depts)]
if "gender" in raw:
    genders = sorted(raw["gender"].dropna().astype(str).unique())
    chosen_genders = st.sidebar.multiselect("Gender", genders, default=genders)
    if chosen_genders:
        filtered = filtered[filtered["gender"].astype(str).isin(chosen_genders)]
st.sidebar.caption(f"{len(filtered):,} patient records in current view")
st.sidebar.markdown("---")
st.sidebar.markdown("<span class='small-note'>Local SQLite • Aggregate analytics • No patient contact details shown</span>", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
 <div class="eyebrow">HOSPITAL INTELLIGENCE / LIVE ANALYTICS</div>
 <h1>Doctors Dashboard <span style="color:#00F5D4">✦</span></h1>
 <p>Patient insights, operational patterns and statistical exploration — in one workspace.</p>
</div>
""", unsafe_allow_html=True)

metrics = kpis(filtered)
if section == "Overview":
    st.markdown("<div class='section-tag'>01 / executive overview</div>", unsafe_allow_html=True)
    st.subheader("Hospital at a glance")
    keys = list(metrics.keys())
    for start in range(0, len(keys), 4):
        cols = st.columns(4)
        for col, key in zip(cols, keys[start:start+4]):
            col.metric(key, metrics[key])
    st.markdown("### Patient registration trend")
    charts = original_dashboard_charts(filtered)
    trend = charts.get("Monthly Patient Trend")
    if trend:
        st.plotly_chart(trend, use_container_width=True, config={"displayModeBar": False})
    c1,c2 = st.columns(2)
    for col, name in [(c1,"Patients by Department"),(c2,"Patients by State")]:
        if name in charts:
            col.plotly_chart(charts[name], use_container_width=True, config={"displayModeBar":False})
    st.markdown("### Dataset snapshot")
    st.dataframe(safe_data(filtered).head(12), use_container_width=True, hide_index=True)
    st.caption("Preview excludes direct identifiers and contact / policy details.")

elif section == "Doctors Dashboard":
    st.markdown("<div class='section-tag'>02 / original notebook visuals</div>", unsafe_allow_html=True)
    st.subheader("All Doctors Dashboard charts")
    st.caption("Complete notebook chart collection: per-column EDA plots, categorical breakdowns, India map, sunburst, monthly and daily trends, and age funnel.")
    for key, fig in original_dashboard_charts(filtered).items():
        with st.container():
            st.markdown(f"**{key}**")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar":False})
    st.caption("The India geographic bubble map uses bundled state-centre coordinates, so it works without an external GeoJSON download. All notebook chart patterns are included above.")

elif section == "Statistical EDA":
    st.markdown("<div class='section-tag'>03 / statistical exploration</div>", unsafe_allow_html=True)
    st.subheader("Distribution & outlier laboratory")
    numeric_cols = [c for c in filtered.select_dtypes(include="number").columns
                    if c.lower() != "patient_id" and filtered[c].notna().sum() > 0]
    if not numeric_cols:
        st.warning("No numeric columns are available for statistical analysis.")
    else:
        selected = st.selectbox("Select a numeric feature", numeric_cols, index=0)
        figs, outlier_df, stats = statistical_charts(filtered, selected)
        stat_cols = st.columns(4)
        stat_cols[0].metric("Mean", f"{stats['mean']:.2f}")
        stat_cols[1].metric("Median", f"{stats['median']:.2f}")
        stat_cols[2].metric("Std. deviation", f"{stats['std']:.2f}")
        stat_cols[3].metric("Outliers (IQR)", f"{stats['outlier_count']:,}", f"{stats['outlier_pct']:.1f}% of values")
        left,right = st.columns(2)
        left.metric("Skewness", f"{stats['skewness']:.3f}")
        right.metric("IQR fences", f"{stats['lower_fence']:.2f} to {stats['upper_fence']:.2f}")
        a,b = st.columns(2)
        for col, name in [(a,"Histogram"),(b,"Box Plot")]:
            col.plotly_chart(figs[name], use_container_width=True, config={"displayModeBar":False})
        c,d = st.columns(2)
        for col, name in [(c,"Violin Plot"),(d,"ECDF")]:
            col.plotly_chart(figs[name], use_container_width=True, config={"displayModeBar":False})
        st.markdown("### Outlier records (values only)")
        st.caption("IQR rule: below Q1 − 1.5×IQR or above Q3 + 1.5×IQR. This flags unusual values; it does not automatically mean an error.")
        st.dataframe(outlier_df, use_container_width=True, hide_index=True)
        st.markdown("### Descriptive statistics")
        desc = filtered[selected].describe().to_frame("Value").round(3)
        st.dataframe(desc, use_container_width=True)

else:
    st.markdown("<div class='section-tag'>04 / data quality</div>", unsafe_allow_html=True)
    st.subheader("Completeness & schema audit")
    quality = data_quality(filtered)
    c1,c2,c3 = st.columns(3)
    c1.metric("Rows", f"{len(filtered):,}")
    c2.metric("Columns", f"{filtered.shape[1]:,}")
    c3.metric("Duplicate rows", f"{filtered.duplicated().sum():,}")
    st.dataframe(quality, use_container_width=True, hide_index=True)
    st.markdown("### Missing values by column")
    missing = quality[quality["Missing Values"] > 0].sort_values("Missing %", ascending=False)
    if missing.empty:
        st.success("No missing values found in the current filtered dataset.")
    else:
        fig = px.bar(missing, x="Column", y="Missing %", text="Missing Values",
                     color="Missing %", color_continuous_scale=["#00BBF9","#F15BB5"],
                     title="Missing-value percentage")
        fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#0A0F1D")
        st.plotly_chart(fig, use_container_width=True)

st.markdown("---")
st.markdown("<div style='text-align:center;color:#60758F;font-size:11px;padding:8px'>MEDIPULSE ANALYTICS • FOR EDUCATIONAL / OPERATIONAL EXPLORATION • VERIFY CLINICAL DECISIONS WITH QUALIFIED STAFF</div>", unsafe_allow_html=True)
