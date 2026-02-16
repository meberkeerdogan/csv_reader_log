import pandas as pd
import streamlit as st
from pathlib import Path
import io

st.set_page_config(page_title="Flight CSV Viewer", layout="wide")

st.title("Flight CSV Viewer")

uploaded = st.file_uploader("Upload your flight CSV", type=["csv"])
if uploaded is None:
    st.stop()

# Read all lines so we can detect the real header row (the one containing 'Date')
lines = uploaded.getvalue().decode("utf-8", errors="replace").splitlines()
header_row = None
for i, line in enumerate(lines):
    if "Date" in line and "," in line:
        header_row = i
        break

if header_row is None:
    st.error("Couldn't find the header row containing 'Date'.")
    st.stop()

# Pandas can read from a string; re-join from the header row onward
csv_text = "\n".join(lines[header_row:])
df = pd.read_csv(io.StringIO(csv_text))

# Drop the extra short-header row if present
first_col = df.columns[0]
df = df[df[first_col].astype(str).str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)].copy()

st.write(f"Rows: {len(df):,}  |  Columns: {len(df.columns):,}")
st.dataframe(df, use_container_width=True)

# Quick plot selector
num_cols = df.select_dtypes(include="number").columns.tolist()
if num_cols:
    col = st.selectbox("Quick plot (numeric column)", num_cols)
    st.line_chart(df[col])
