"""
flight_csv_reader.py

Reads Garmin-like flight log CSV files that contain:
- a metadata line starting with '#airframe_info'
- one or more header rows
- data rows

We:
1) Find the row that contains the real column header (the one with "Date")
2) Read the CSV starting from that header
3) Clean and convert important columns
4) Create a combined timestamp
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd


def find_header_row(csv_path: Path, must_contain: str = "Date") -> int:
    """
    Return the 0-based line index where the real header row starts.

    We scan the file line-by-line until we find a line that contains `must_contain`
    as a comma-separated column name (e.g., "Date (yyyy-mm-dd)").
    """
    with csv_path.open("r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            # quick check: header line should contain "Date" and commas
            if must_contain in line and "," in line:
                return i

    raise ValueError(f"Could not find a header row containing '{must_contain}' in {csv_path}")


def load_flight_log(csv_path: str | Path) -> pd.DataFrame:
    csv_path = Path(csv_path)

    header_row = find_header_row(csv_path, must_contain="Date")
    # Read from the detected header row.
    # Important: your file also has another "short header" row right after the long header.
    # We'll drop it after loading by filtering out rows where Date == "Lcl Date" etc.
    df = pd.read_csv(csv_path, header=header_row)

    # --- Basic cleanup: drop the extra "short header" row if it got read as data ---
    # In your sample, there's a row like: "Lcl Date,Lcl Time,UTC Time,..."
    # That row ends up in the Date column as a string "Lcl Date".
    date_col = df.columns[0]  # first column is the Date column
    df = df[df[date_col].astype(str).str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)].copy()

    # --- Rename a couple key columns to convenient names (optional but nice) ---
    # We'll keep the original long names too, but create a few standard aliases.
    # Adjust these if your file uses slightly different header text.
    rename_map = {
        "Date (yyyy-mm-dd)": "date",
        "Time (hh:mm:ss)": "time_local",
        "UTC Time (hh:mm:ss)": "time_utc",
        "Latitude (deg)": "lat_deg",
        "Longitude (deg)": "lon_deg",
        "GPS Altitude (ft)": "gps_alt_ft",
        "GPS Ground Speed (kt)": "gnd_spd_kt",
        "GPS Ground Track (deg)": "trk_deg",
        "Pressure Altitude (ft)": "press_alt_ft",
        "Baro Altitude (ft)": "baro_alt_ft",
        "Indicated Airspeed (kt)": "ias_kt",
        "True Airspeed (kt)": "tas_kt",
        "Pitch (deg)": "pitch_deg",
        "Roll (deg)": "roll_deg",
        "Vertical Speed (ft/min)": "vs_fpm",
    }
    existing = {k: v for k, v in rename_map.items() if k in df.columns}
    df = df.rename(columns=existing)

    # --- Convert important numeric columns (they may contain blanks) ---
    numeric_cols = [
        "lat_deg", "lon_deg", "gps_alt_ft", "gnd_spd_kt", "trk_deg",
        "press_alt_ft", "baro_alt_ft", "ias_kt", "tas_kt",
        "pitch_deg", "roll_deg", "vs_fpm",
    ]
    for c in numeric_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    # --- Build a timestamp ---
    # We'll use UTC date + UTC time if present; otherwise local date+time.
    if "date" in df.columns and "time_utc" in df.columns:
        df["timestamp_utc"] = pd.to_datetime(
            df["date"].astype(str) + " " + df["time_utc"].astype(str),
            errors="coerce",
            utc=True
        )
    elif "date" in df.columns and "time_local" in df.columns:
        # Not strictly UTC, but still a useful timeline
        df["timestamp_local"] = pd.to_datetime(
            df["date"].astype(str) + " " + df["time_local"].astype(str),
            errors="coerce"
        )

    # Optional: sort by time
    if "timestamp_utc" in df.columns:
        df = df.sort_values("timestamp_utc")
    elif "timestamp_local" in df.columns:
        df = df.sort_values("timestamp_local")

    df = df.reset_index(drop=True)
    return df


def main():
    # Put your filename here
    csv_file = "flight_log.csv"

    df = load_flight_log(csv_file)

    print("\n--- Loaded flight log ---")
    print("Rows:", len(df))
    print("Columns:", len(df.columns))
    print("\nHead:")
    print(df.head(5).to_string(index=False))

    # Quick sanity checks (examples)
    if {"gnd_spd_kt", "gps_alt_ft"}.issubset(df.columns):
        print("\n--- Quick stats ---")
        print("Ground speed (kt):")
        print(df["gnd_spd_kt"].describe())
        print("\nGPS altitude (ft):")
        print(df["gps_alt_ft"].describe())

    # Example: find takeoff-ish moments (speed threshold)
    if "gnd_spd_kt" in df.columns:
        moving = df[df["gnd_spd_kt"] > 30]  # tweak threshold
        if not moving.empty:
            tcol = "timestamp_utc" if "timestamp_utc" in df.columns else "timestamp_local"
            if tcol in df.columns:
                print(f"\nFirst moving sample (>30 kt): {moving[tcol].iloc[0]}")
                print(f"Last moving sample (>30 kt):  {moving[tcol].iloc[-1]}")


if __name__ == "__main__":
    main()
