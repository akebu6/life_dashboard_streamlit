# 2027 Life Dashboard (Modular Streamlit + Notion)

Live-synced personal dashboard pulling directly from Notion across **Finances & Goals**, **Project 50**, **Resets**, and **Comrades 2027**.

## Structure
```text
├── app.py                # Slim entrypoint: sidebar, data load, tabs
├── config.py             # Notion DB IDs, targets, key dates, palette
├── styles.py             # CSS, KPI/insight cards, Plotly theme
├── notion_client.py      # Token lookup, Notion API pagination & parser
├── metrics.py            # Streaks, goal pace, readiness run adjuster
├── views/
│   ├── overview.py       # Command Center tab
│   ├── finances.py       # Finances & Goals tab
│   ├── project50.py      # Project 50 tab + heatmap
│   ├── resets.py         # Weekly/Monthly/Quarterly Resets tab
│   └── comrades.py       # Comrades 2027 + Readiness-Adjusted Run tab
├── requirements.txt
├── .gitignore
└── secrets.toml.example
```

## Readiness-Adjusted Run Distance
Uses your **Sleep (hrs)**, **Sleep Score (0–100)**, **Energy (1–5)**, and **Soreness (1–5)** to calculate a 0–100 readiness score:
- **Green (72–100):** **100%** of planned km
- **Amber (50–71):** **80%** of planned km (keep strictly easy, RPE 2–3)
- **Red (<50 or severe sleep/soreness flag):** **55%** easy shakeout — or **0 km** if soreness is 4.5–5/5

## Running Locally
```bash
pip install -r requirements.txt
mkdir -p .streamlit
cp secrets.toml.example .streamlit/secrets.toml  # add NOTION_TOKEN
streamlit run app.py
```

**Never commit `.streamlit/secrets.toml` to GitHub.**
