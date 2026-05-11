"""
FCRAA mapper — Fiera Capital Recommended Asset Allocation

Raw scraper output:
  {"records": [{"date": "YYYY-MM", "rows": {
      "MARK":      {"strat": float|None, "dev": float|None},
      "BONDS":     {"strat": float|None, "dev": float|None},
      "CANEQUITY": {"strat": float|None, "dev": float|None},
      "USEQUITY":  {"strat": float|None, "dev": float|None},
      "INTEQUITY": {"strat": float|None, "dev": float|None},
      "EMEQUITY":  {"strat": float|None, "dev": float|None},
      "NTRADINC":  {"strat": float|None, "dev": float|None},
  }}]}

Output format: AfricaAI 2-header-row
  Row 0: codes
  Row 1: descriptions
  Row 2+: YYYY-MM data rows, 14 value columns

Column order: 7 STRAT series (MARK→NTRADINC), then 7 DEV series (MARK→NTRADINC).

Format change note: BONDS and CANEQUITY are NaN from 2025-11 onwards
(table restructured to global portfolio format).
"""

import os

import pandas as pd

COLUMN_HEADERS = {
    "codes": [
        None,
        "FCRAA.MARK.STRAT.M",
        "FCRAA.BONDS.STRAT.M",
        "FCRAA.CANEQUITY.STRAT.M",
        "FCRAA.USEQUITY.STRAT.M",
        "FCRAA.INTEQUITY.STRAT.M",
        "FCRAA.EMEQUITY.STRAT.M",
        "FCRAA.NTRADINC.STRAT.M",
        "FCRAA.MARK.DEV.M",
        "FCRAA.BONDS.DEV.M",
        "FCRAA.CANEQUITY.DEV.M",
        "FCRAA.USEQUITY.DEV.M",
        "FCRAA.INTEQUITY.DEV.M",
        "FCRAA.EMEQUITY.DEV.M",
        "FCRAA.NTRADINC.DEV.M",
    ],
    "descriptions": [
        None,
        "Fiera Capital Recommended Asset Allocation, Money Market, Strategy",
        "Fiera Capital Recommended Asset Allocation, Canadian Bonds, Strategy",
        "Fiera Capital Recommended Asset Allocation, Canadian Equity Large Cap, Strategy",
        "Fiera Capital Recommended Asset Allocation, U.S. Equity, Strategy",
        "Fiera Capital Recommended Asset Allocation, International Equity, Strategy",
        "Fiera Capital Recommended Asset Allocation, Emerging Market Equity, Strategy",
        "Fiera Capital Recommended Asset Allocation, Non-Traditional Income, Strategy",
        "Fiera Capital Recommended Asset Allocation, Money Market, Deviation",
        "Fiera Capital Recommended Asset Allocation, Canadian Bonds, Deviation",
        "Fiera Capital Recommended Asset Allocation, Canadian Equity Large Cap, Deviation",
        "Fiera Capital Recommended Asset Allocation, U.S. Equity, Deviation",
        "Fiera Capital Recommended Asset Allocation, International Equity, Deviation",
        "Fiera Capital Recommended Asset Allocation, Emerging Market Equity, Deviation",
        "Fiera Capital Recommended Asset Allocation, Non-Traditional Income, Deviation",
    ],
}

# Internal scraper keys → (strat_col_index, dev_col_index) in output (1-based, matching COLUMN_HEADERS)
_KEY_COLS = {
    "MARK":      (1, 8),
    "BONDS":     (2, 9),
    "CANEQUITY": (3, 10),
    "USEQUITY":  (4, 11),
    "INTEQUITY": (5, 12),
    "EMEQUITY":  (6, 13),
    "NTRADINC":  (7, 14),
}


def _record_to_row(record: dict) -> list:
    """Convert one scraped record to a 15-element output row [date, v1, ..., v14]."""
    row = [record["date"]] + [None] * 14
    for key, (strat_idx, dev_idx) in _KEY_COLS.items():
        entry = record.get("rows", {}).get(key, {})
        row[strat_idx] = entry.get("strat")
        row[dev_idx]   = entry.get("dev")
    return row


def map_to_output(scraped: dict, existing_path: str = None) -> pd.DataFrame:
    """
    Merge new scraped records into existing history.

    existing_path: path to an existing DATA xlsx (rows 0/1 = headers, row 2+ = data).
                   If None, starts with an empty history.
    Returns a DataFrame with 2 header rows followed by merged, date-sorted data rows.
    """
    existing_rows = {}

    if existing_path and os.path.exists(existing_path):
        ex = pd.read_excel(existing_path, header=None)
        for _, r in ex.iloc[2:].iterrows():
            date_val = str(r.iloc[0]) if pd.notna(r.iloc[0]) else None
            if date_val:
                existing_rows[date_val] = list(r)
        print(f"[mapper] Loaded {len(existing_rows)} existing rows from {existing_path}")

    for record in scraped.get("records", []):
        row = _record_to_row(record)
        existing_rows[record["date"]] = row
        print(f"[mapper] Mapped {record['date']}")

    sorted_rows = [existing_rows[d] for d in sorted(existing_rows)]
    all_rows = (
        [COLUMN_HEADERS["codes"], COLUMN_HEADERS["descriptions"]]
        + sorted_rows
    )
    return pd.DataFrame(all_rows)


def build_metadata_rows() -> list:
    codes = COLUMN_HEADERS["codes"][1:]
    descs = COLUMN_HEADERS["descriptions"][1:]
    rows = []
    for code, desc in zip(codes, descs):
        rows.append({
            "CODE":              code,
            "DESCRIPTION":       desc,
            "FREQUENCY":         "Monthly",
            "UNIT":              "%",
            "SOURCE_NAME":       "Fiera Capital",
            "SOURCE_URL":        "https://www.fieracapital.com/en/insights",
            "DATASET":           "FCRAA",
            "NEXT_RELEASE_DATE": "",
        })
    return rows
