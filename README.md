# MediPulse — Doctors Dashboard & Statistical EDA

A Streamlit frontend with a separate Python analytics backend, built from the supplied
`Doctors's Dashboard EDA.ipynb` and `hims(5).db`.

## Project structure

```text
doctors_dashboard_project/
├── app.py                 # Streamlit frontend (black / neon theme)
├── backend.py             # SQLite loading, KPIs, chart generation, EDA functions
├── requirements.txt
├── README.md
└── data/
    └── hims.db            # Supplied SQLite database
```

## Run locally

Python 3.10+ is recommended.

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

The app opens in your browser (normally http://localhost:8501).

## Sections

1. **Overview** — KPI cards, registration trend, department/state charts and a safe data preview.
2. **Doctors Dashboard** — notebook-derived category charts, box plots, department/allergy sunburst,
   monthly and day-of-month registration trends, age-group funnel and state distribution.
3. **Statistical EDA** — histogram, box plot, violin plot, ECDF, descriptive statistics, skewness
   and IQR-based outlier identification for numeric fields.
4. **Data Quality** — data types, missing-value counts/percentages, unique values and duplicate rows.

## Design / implementation notes

- Frontend and backend are separate files (`app.py` and `backend.py`).
- The dashboard uses Plotly charts with a dark, neon-accented visual theme.
- The original notebook's monthly/day aggregation and age-bin chart have been made robust.
- The state-level visualization is a bar chart rather than a GeoJSON choropleth, avoiding a
  runtime dependency on an external map file/network connection.
- The supplied database includes personal/contact and government-ID-like fields. The UI
  intentionally omits names, phone numbers, email addresses, Aadhaar, addresses, emergency
  contacts and insurance policy numbers from previews and visualizations. Keep the database
  access-controlled and do not publish it to a public repository.
- This is an analytics/education dashboard, not a clinical decision-support system.
# doctor-s-dashboard
