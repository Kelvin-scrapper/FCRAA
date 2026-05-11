"""
FCRAA scraper — Fiera Capital Recommended Asset Allocation

Source: https://www.fieracapital.com/en/insights
Finds the latest "Global Asset Allocation Team Market Update" article,
downloads its PDF, and extracts the "Current Strategy — Traditional and
Non-Traditional Portfolios" table.

Period note: the report for month N contains data as of month N-1.
Period is read directly from "as of {Month} DD, YYYY" in the PDF.

Returns:
  {
    "records": [
      {
        "date": "YYYY-MM",
        "rows": {
          "MARK":      {"strat": float|None, "dev": float|None},
          "BONDS":     {"strat": float|None, "dev": float|None},
          "CANEQUITY": {"strat": float|None, "dev": float|None},
          "USEQUITY":  {"strat": float|None, "dev": float|None},
          "INTEQUITY": {"strat": float|None, "dev": float|None},
          "EMEQUITY":  {"strat": float|None, "dev": float|None},
          "NTRADINC":  {"strat": float|None, "dev": float|None},
        }
      }
    ]
  }

Usage:
  cd FCRAA
  python -c "import scraper; print(scraper.fetch_data())"
"""

import os
import re
import sys

import requests
from bs4 import BeautifulSoup

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

INSIGHTS_URL = "https://www.fieracapital.com/en/insights"
_BASE_URL = "https://www.fieracapital.com"

_MONTH_NUM = {
    "january": "01", "february": "02", "march": "03", "april": "04",
    "may": "05", "june": "06", "july": "07", "august": "08",
    "september": "09", "october": "10", "november": "11", "december": "12",
}

# Row label keywords → internal key (more-specific first)
_ROW_LABEL_MAP = [
    ("canadian equity large cap", "CANEQUITY"),
    ("canadian bonds",            "BONDS"),
    ("money market",              "MARK"),
    ("u.s. equity",               "USEQUITY"),
    ("international equity",      "INTEQUITY"),
    ("emerging market equity",    "EMEQUITY"),
    ("non-traditional income",    "NTRADINC"),
]


def _row_key(label: str) -> str | None:
    lower = label.strip().lower()
    for keyword, key in _ROW_LABEL_MAP:
        if keyword in lower:
            return key
    return None


def _find_latest_article_url(soup) -> str | None:
    for a in soup.find_all("a", href=True):
        txt = a.get_text(strip=True).lower()
        href = a["href"]
        if "global asset allocation team market update" in txt and href not in ("#", "/"):
            return href if href.startswith("http") else _BASE_URL + href
    return None


def _find_pdf_link(article_soup) -> str | None:
    for a in article_soup.find_all("a", href=True):
        txt = a.get_text(strip=True).lower()
        href = a["href"]
        if "download" in txt and ".pdf" in href.lower():
            return href if href.startswith("http") else _BASE_URL + href
        if ".pdf" in href.lower() and "market-update" in href.lower():
            return href if href.startswith("http") else _BASE_URL + href
    return None


def _parse_percent(s: str) -> float | None:
    s = s.strip().rstrip("%").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _parse_pdf(pdf_path: str) -> dict | None:
    import pdfplumber

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            if "current strategy" not in text.lower():
                continue

            # Extract period from "as of Month DD, YYYY"
            m = re.search(r"as of (\w+)\s+\d+,\s*(\d{4})", text, re.IGNORECASE)
            if not m:
                print("[scraper] WARNING: could not find 'as of' date in PDF")
                return None
            month_name = m.group(1).lower()
            year = m.group(2)
            month_num = _MONTH_NUM.get(month_name)
            if not month_num:
                print(f"[scraper] WARNING: unrecognised month name: {month_name!r}")
                return None
            period = f"{year}-{month_num}"
            print(f"[scraper] Period extracted: {period}")

            # Parse each line: label + 5 numeric values (MIN BM MAX STRATEGY +/-)
            rows = {}
            for line in text.splitlines():
                nums = re.findall(r"([+-]?\d+\.?\d*)\s*%", line)
                if len(nums) < 5:
                    continue
                label = re.sub(r"[+-]?\d+\.?\d*\s*%.*", "", line).strip()
                key = _row_key(label)
                if key:
                    strat = _parse_percent(nums[3])
                    dev   = _parse_percent(nums[4])
                    rows[key] = {"strat": strat, "dev": dev}
                    print(f"[scraper]   {key}: strat={strat}, dev={dev}")

            return {"date": period, "rows": rows}

    print("[scraper] WARNING: Current Strategy page not found in PDF")
    return None


def _download_file(url: str, downloads_dir: str) -> str:
    filename = os.path.basename(url.split("?")[0])
    local_path = os.path.join(downloads_dir, filename)
    if os.path.exists(local_path):
        print(f"[scraper] Using cached {filename}")
    else:
        print(f"[scraper] Downloading {filename}...")
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
        r.raise_for_status()
        with open(local_path, "wb") as f:
            f.write(r.content)
        print(f"[scraper] Saved ({len(r.content):,} bytes)")
    return local_path


def fetch_data(downloads_dir: str = "downloads") -> dict:
    os.makedirs(downloads_dir, exist_ok=True)
    hdrs = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    # Step 1: find the latest article URL
    r = requests.get(INSIGHTS_URL, headers=hdrs, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    article_url = _find_latest_article_url(soup)
    if not article_url:
        raise RuntimeError("Could not find latest Global Asset Allocation report article")
    print(f"[scraper] Latest article: {article_url}")

    # Step 2: find the PDF download link on the article page
    r2 = requests.get(article_url, headers=hdrs, timeout=30)
    r2.raise_for_status()
    soup2 = BeautifulSoup(r2.text, "html.parser")
    pdf_url = _find_pdf_link(soup2)
    if not pdf_url:
        raise RuntimeError(f"Could not find PDF link on article page: {article_url}")
    print(f"[scraper] PDF URL: {pdf_url}")

    # Step 3: download and parse the PDF
    local_pdf = _download_file(pdf_url, downloads_dir)
    record = _parse_pdf(local_pdf)
    if not record:
        raise RuntimeError(f"Failed to extract data from PDF: {local_pdf}")

    return {"records": [record]}
