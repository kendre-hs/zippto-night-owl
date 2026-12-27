# Zippto Night Owl: do late-night orders make money?

India AI Open, Round 2, Data Analyst (Build).

## Run
    pip install -r requirements.txt
    python run_all.py
    streamlit run app/streamlit_app.py

Raw data goes in `data/raw/`.

## Code
- `src/clean.py` data cleaning with checks
- `src/metrics.py` margin build-up, shared by all analysis
- `src/questions.py` the 12 questions and their queries
- `src/experiment.py`, `src/scenario.py`, `src/habit.py` deeper analysis
- `app/streamlit_app.py` dashboard

## Deliverables
- Report with CFO memo: `report/Zippto_Night_Owl_Report.pdf` (rebuild: `pip install reportlab`, then `python src/make_report.py`)
- Notebook: `notebooks/analysis.ipynb`

## Links
- Live dashboard: https://zippto-night-owl-kendre-hs.streamlit.app/
- Report: https://github.com/kendre-hs/zippto-night-owl/blob/main/report/Zippto_Night_Owl_Report.pdf
