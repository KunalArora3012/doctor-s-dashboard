"""
Doctors Dashboard analytics backend.
Loads the supplied SQLite database, computes safe aggregate metrics and builds Plotly figures.
Sensitive identifiers/contact fields are deliberately excluded from dashboard outputs.
"""
from __future__ import annotations
import sqlite3
from pathlib import Path
from typing import Optional
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB = BASE_DIR / "data" / "hims.db"

SENSITIVE_COLUMNS = {
    "fullname", "mobile", "email", "aadhaar", "address", "pincode",
    "emergency_name", "emergency_number", "policy_number", "password", "dob"
}
CATEGORY_COLUMNS = [
    "gender", "marital_status", "area", "city", "state", "blood_group",
    "symptoms", "current_condition", "allergies", "previous_surgery", "department"
]
NEON = ["#00F5D4", "#00BBF9", "#F15BB5", "#FEE440", "#9B5DE5", "#FF6B6B", "#7AE582"]

def load_patients(db_path: Optional[str] = None) -> pd.DataFrame:
    path = Path(db_path) if db_path else DEFAULT_DB
    if not path.exists():
        raise FileNotFoundError(f"Database not found: {path}")
    with sqlite3.connect(str(path)) as conn:
        tables = pd.read_sql_query(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'", conn
        )["name"].tolist()
        if "patients" not in tables:
            raise ValueError("The database does not contain a 'patients' table.")
        df = pd.read_sql_query('SELECT * FROM "patients"', conn)
    if "created_at" in df:
        df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce")
    if "age" in df:
        df["age"] = pd.to_numeric(df["age"], errors="coerce")
    return df

def safe_data(df: pd.DataFrame) -> pd.DataFrame:
    return df.drop(columns=[c for c in df.columns if c.lower() in SENSITIVE_COLUMNS], errors="ignore").copy()

def kpis(df: pd.DataFrame) -> dict:
    patients = df["patient_id"].nunique() if "patient_id" in df else len(df)
    age = pd.to_numeric(df.get("age", pd.Series(dtype=float)), errors="coerce")
    insurance = df.get("has_insurance", pd.Series(dtype=str)).astype(str).str.lower().eq("yes")
    providers = df.get("insurance_provider", pd.Series(dtype=str)).replace("", np.nan).nunique()
    departments = df.get("department", pd.Series(dtype=str)).replace("", np.nan).nunique()
    doctors = df.get("preferred_doctor", pd.Series(dtype=str)).replace("", np.nan).nunique()
    duration = df.get("symptom_duration", pd.Series(dtype=str)).astype(str).str.extract(r"(\d+)")[0]
    duration = pd.to_numeric(duration, errors="coerce")
    return {
        "Total Patients": int(patients),
        "Average Age": round(float(age.mean()), 1) if age.notna().any() else 0,
        "Insured Patients": f"{insurance.mean()*100:.1f}%" if len(insurance) else "0%",
        "Insurance Providers": int(providers),
        "Departments": int(departments),
        "Doctors": int(doctors),
        "Avg. Symptom Duration": f"{duration.mean():.1f} days" if duration.notna().any() else "N/A",
    }

def _base_layout(fig, height=360):
    fig.update_layout(
        template="plotly_dark", height=height,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(10,15,30,0.72)",
        font=dict(family="Inter, Arial", color="#DCE7F7"),
        title_font=dict(color="#00F5D4", size=17),
        margin=dict(l=25, r=20, t=55, b=35),
        legend_title_text=""
    )
    fig.update_xaxes(gridcolor="rgba(150,170,200,.12)", zerolinecolor="rgba(150,170,200,.2)")
    fig.update_yaxes(gridcolor="rgba(150,170,200,.12)", zerolinecolor="rgba(150,170,200,.2)")
    return fig

def category_chart(df: pd.DataFrame, column: str):
    if column not in df or df[column].dropna().empty:
        return None
    d = df[column].fillna("Unknown").astype(str).str.strip().replace("", "Unknown")
    counts = d.value_counts().head(25).rename_axis(column).reset_index(name="Patients")
    fig = px.bar(counts, x=column, y="Patients", color=column, text="Patients",
                 color_discrete_sequence=NEON, title=f"Patients by {column.replace('_',' ').title()}")
    fig.update_traces(textposition="outside", marker_line_width=0)
    fig.update_layout(showlegend=False, xaxis_tickangle=-25)
    return _base_layout(fig, 390)

def original_dashboard_charts(df: pd.DataFrame) -> dict:
    """Recreates every charting pattern present in the supplied EDA notebook."""
    charts = {}

    # Notebook cell 19: one chart for every eligible column (numeric -> box,
    # categorical/object -> patient-count bar), excluding identifier columns.
    for col in df.columns:
        if "id" in col.lower() or col.lower() in SENSITIVE_COLUMNS:
            continue
        series = df[col]
        if pd.api.types.is_numeric_dtype(series) and series.notna().any():
            fig = px.box(df, y=col, points="outliers", color_discrete_sequence=[NEON[2]],
                         title=f"{col.replace('_',' ').title()} — Box Plot")
            charts[f"Column EDA — {col.title()} (Box)"] = _base_layout(fig, 330)
        elif (pd.api.types.is_object_dtype(series) or isinstance(series.dtype, pd.CategoricalDtype)) and series.notna().any():
            tmp = pd.DataFrame({col: series.fillna("Unknown").astype(str),
                                "patient_id": df.get("patient_id", pd.Series(range(len(df))))})
            counts = tmp.groupby(col, dropna=False)["patient_id"].nunique().reset_index(name="Patients")
            counts = counts.sort_values("Patients", ascending=False).head(30)
            fig = px.bar(counts, x=col, y="Patients", color=col, text="Patients",
                         color_discrete_sequence=NEON,
                         title=f"Column EDA — Patient Count by {col.replace('_',' ').title()}")
            fig.update_layout(showlegend=False, xaxis_tickangle=-30)
            fig.update_traces(textposition="outside")
            charts[f"Column EDA — {col.title()} (Bar)"] = _base_layout(fig, 370)

    # Notebook cell 24: explicit categorical charts for all listed dimensions.
    for col in CATEGORY_COLUMNS:
        fig = category_chart(df, col)
        if fig is not None:
            charts[f"Patients by {col.replace('_',' ').title()}"] = fig

    # Notebook cell 29: dependable India map. Use a geographic bubble map with
    # bundled state centroids so it works offline and does not depend on a
    # remote GeoJSON URL / mismatched NAME_1 property values.
    if {"state", "patient_id"}.issubset(df.columns):
        state_counts = df.groupby("state", dropna=True)["patient_id"].nunique().reset_index(name="Patients")
        state_counts["State"] = state_counts["state"].astype(str).str.strip().str.title()
        state_counts["State"] = state_counts["State"].replace({"New Delhi": "Delhi"})
        centroids = {
            "Andhra Pradesh": (15.9129, 79.7400), "Chandigarh": (30.7333, 76.7794),
            "Delhi": (28.6139, 77.2090), "Gujarat": (22.2587, 71.1924),
            "Haryana": (29.0588, 76.0856), "Karnataka": (15.3173, 75.7139),
            "Kerala": (10.8505, 76.2711), "Madhya Pradesh": (22.9734, 78.6569),
            "Maharashtra": (19.7515, 75.7139), "Punjab": (31.1471, 75.3412),
            "Rajasthan": (27.0238, 74.2179), "Tamil Nadu": (11.1271, 78.6569),
            "Telangana": (18.1124, 79.0193), "Uttar Pradesh": (26.8467, 80.9462),
            "Uttarakhand": (30.0668, 79.0193), "West Bengal": (22.9868, 87.8550),
            "Bihar": (25.0961, 85.3131), "Odisha": (20.9517, 85.0985),
            "Assam": (26.2006, 92.9376), "Jharkhand": (23.6102, 85.2799),
            "Goa": (15.2993, 74.1240), "Himachal Pradesh": (31.1048, 77.1734),
            "Jammu And Kashmir": (33.7782, 76.5762), "Sikkim": (27.5330, 88.5122),
        }
        state_counts["lat"] = state_counts["State"].map(lambda x: centroids.get(x, (np.nan, np.nan))[0])
        state_counts["lon"] = state_counts["State"].map(lambda x: centroids.get(x, (np.nan, np.nan))[1])
        map_data = state_counts.dropna(subset=["lat", "lon"])
        if not map_data.empty:
            fig = px.scatter_geo(
                map_data, lat="lat", lon="lon", size="Patients", color="Patients",
                hover_name="State", hover_data={"Patients": True, "lat": False, "lon": False},
                text="State", size_max=38,
                color_continuous_scale=["#172554", "#00BBF9", "#00F5D4"],
                title="India — Patient Distribution by State (Geographic Bubble Map)")
            fig.update_traces(marker=dict(line=dict(color="#E8F1FF", width=0.7)), textposition="top center")
            fig.update_geos(scope="asia", center=dict(lat=22.5, lon=82.5), projection_scale=4.2,
                            showland=True, landcolor="#111C2D", showcountries=True,
                            countrycolor="#50627A", showcoastlines=True, coastlinecolor="#50627A",
                            showocean=True, oceancolor="#07111F", bgcolor="rgba(0,0,0,0)")
            charts["India State Map"] = _base_layout(fig, 520)

    # Notebook cell 31: department/allergy sunburst.
    if {"department", "allergies", "patient_id"}.issubset(df.columns):
        d = df.copy()
        d["allergies"] = d["allergies"].fillna("Unknown").astype(str).replace("", "Unknown")
        d["department"] = d["department"].fillna("Unknown").astype(str)
        sun = d.groupby(["department", "allergies"], dropna=False)["patient_id"].nunique().reset_index(name="Patients")
        fig = px.sunburst(sun, path=["department", "allergies"], values="Patients",
                          color="Patients", color_continuous_scale=["#172554", "#00BBF9", "#00F5D4"],
                          title="Department → Allergy Profile")
        charts["Department & Allergy Sunburst"] = _base_layout(fig, 450)

    # Notebook cells 32–36: monthly and day-of-month registration lines.
    if "created_at" in df and df["created_at"].notna().any():
        d = df.dropna(subset=["created_at"]).copy()
        d["created_at"] = pd.to_datetime(d["created_at"], errors="coerce")
        d = d.dropna(subset=["created_at"])
        if not d.empty:
            id_col = "patient_id" if "patient_id" in d else d.columns[0]
            d["Month"] = d["created_at"].dt.month
            monthly = d.groupby("Month")[id_col].nunique().reset_index(name="Patients")
            fig = px.line(monthly, x="Month", y="Patients", markers=True,
                          title="Patient Registrations by Month", color_discrete_sequence=[NEON[1]])
            fig.update_traces(line_width=3, marker_size=8)
            charts["Monthly Patient Trend"] = _base_layout(fig, 350)
            d["Day of Month"] = d["created_at"].dt.day
            daily = d.groupby("Day of Month")[id_col].nunique().reset_index(name="Patients")
            fig = px.line(daily, x="Day of Month", y="Patients", markers=True,
                          title="Patient Registrations by Day of Month", color_discrete_sequence=[NEON[2]])
            fig.update_traces(line_width=3, marker_size=7)
            charts["Daily Registration Pattern"] = _base_layout(fig, 350)

    # Notebook cells 37–39: five-bin age funnel.
    if "age" in df and "patient_id" in df:
        age = pd.to_numeric(df["age"], errors="coerce")
        age_bins = pd.cut(age, bins=5, labels=["5 to 20", "20 to 35", "35 to 50", "50 to 65", "65 to 80"])
        age_df = pd.DataFrame({"Age Group": age_bins, "patient_id": df["patient_id"]}).dropna()
        age_df = age_df.groupby("Age Group", observed=True)["patient_id"].nunique().reset_index(name="Patients")
        if not age_df.empty:
            fig = px.funnel(age_df, x="Patients", y="Age Group", color="Age Group",
                            color_discrete_sequence=NEON, title="Patients by Age Group")
            charts["Age Group Funnel"] = _base_layout(fig, 380)
    return charts

def statistical_charts(df: pd.DataFrame, selected_column: str):
    series = pd.to_numeric(df[selected_column], errors="coerce").dropna()
    if series.empty:
        return {}, pd.DataFrame(), {}
    q1, q3 = series.quantile([0.25, 0.75])
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    outliers = series[(series < lower) | (series > upper)]
    stats = {
        "count": int(series.count()), "mean": float(series.mean()),
        "median": float(series.median()), "std": float(series.std()),
        "min": float(series.min()), "q1": float(q1), "q3": float(q3),
        "max": float(series.max()), "skewness": float(series.skew()),
        "lower_fence": float(lower), "upper_fence": float(upper),
        "outlier_count": int(len(outliers)), "outlier_pct": float(len(outliers)/len(series)*100)
    }
    figs = {}
    hist = px.histogram(series, nbins=30, marginal="rug", title=f"{selected_column.title()} Distribution",
                        color_discrete_sequence=[NEON[0]])
    hist.update_traces(marker_line_color="#07111F", marker_line_width=1)
    figs["Histogram"] = _base_layout(hist, 370)
    box = px.box(series, points="outliers", title=f"{selected_column.title()} — Outlier View",
                 color_discrete_sequence=[NEON[2]])
    figs["Box Plot"] = _base_layout(box, 350)
    violin = px.violin(series, box=True, points="outliers", title=f"{selected_column.title()} — Violin Plot",
                       color_discrete_sequence=[NEON[1]])
    figs["Violin Plot"] = _base_layout(violin, 350)
    ecdf = px.ecdf(series, title=f"{selected_column.title()} — Cumulative Distribution",
                   color_discrete_sequence=[NEON[4]])
    figs["ECDF"] = _base_layout(ecdf, 350)
    outlier_df = pd.DataFrame({"Value": outliers.values})
    return figs, outlier_df, stats

def data_quality(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "Column": df.columns,
        "Data Type": [str(x) for x in df.dtypes],
        "Missing Values": [int(x) for x in df.isna().sum()],
        "Missing %": [round(float(x), 2) for x in df.isna().mean()*100],
        "Unique Values": [int(df[c].nunique(dropna=True)) for c in df.columns],
    })
