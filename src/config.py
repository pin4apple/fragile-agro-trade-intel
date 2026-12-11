from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

COMTRADE_PREVIEW_URL = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
COMTRADE_REPORTERS_REF_URL = "https://comtradeapi.un.org/files/v1/app/reference/Reporters.json"

FRAGILE_COUNTRIES = {
    4: {"name": "Afghanistan", "region": "South/Central Asia"},
    466: {"name": "Mali", "region": "Sahel"},
    854: {"name": "Burkina Faso", "region": "Sahel"},
    562: {"name": "Niger", "region": "Sahel"},
}

AGGREGATE_REPORTER_CODES = {0, 97}

COMMODITIES = {
    "080211": {"name": "Almonds, in shell", "stage": "raw", "group": "Almonds"},
    "080212": {"name": "Almonds, shelled", "stage": "processed", "group": "Almonds"},
    "080131": {"name": "Cashew nuts, in shell", "stage": "raw", "group": "Cashew"},
    "080132": {"name": "Cashew nuts, shelled", "stage": "processed", "group": "Cashew"},
    "080620": {"name": "Grapes, dried (raisins)", "stage": "processed", "group": "Dried Fruit"},
    "091020": {"name": "Saffron", "stage": "high_value_spice", "group": "Spices"},
    "120740": {"name": "Sesame seeds", "stage": "raw", "group": "Oilseeds"},
    "520100": {"name": "Cotton, not carded or combed", "stage": "raw", "group": "Cotton"},
}

YEARS = [2019, 2020, 2021, 2022, 2023, 2024]
CIF_FOB_DISCOUNT = 0.90
