"""
config.py — Central configuration for the Crop Monitoring System
Field: Chak 7-11/L, Lahorianwala, District Sahiwal, Punjab, Pakistan
"""

from datetime import datetime, timedelta

# ─────────────────────────────────────────────────────────────────────────────
# GOOGLE EARTH ENGINE PROJECT
# ─────────────────────────────────────────────────────────────────────────────

GEE_PROJECT_ID = "crop-monitoring-493805"

# ─────────────────────────────────────────────────────────────────────────────
# FIELD CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

# Field boundary coordinates — clockwise order (latitude, longitude)
FIELD_COORDINATES = [
    [30.54664, 72.81269],
    [30.54667, 72.81406],
    [30.54519, 72.81406],
    [30.54519, 72.81269],
    [30.54664, 72.81269],  # closing point
]

# Approximate field center (lat, lon)
FIELD_CENTER = [30.54591, 72.81338]

# Human-readable field metadata
FIELD_INFO = {
    "name": "Chak 7-11/L, Lahorianwala",
    "district": "Sahiwal",
    "province": "Punjab, Pakistan",
    "area_hectares": 1.6,
    "area_acres": 4.0,
    "coordinates_wgs84": "30.5452°N – 30.5467°N, 72.8127°E – 72.8141°E",
}

# ─────────────────────────────────────────────────────────────────────────────
# DATE RANGE (default: last 30 days)
# ─────────────────────────────────────────────────────────────────────────────

DEFAULT_END_DATE   = datetime.now()
DEFAULT_START_DATE = datetime.now() - timedelta(days=30)

# ─────────────────────────────────────────────────────────────────────────────
# SENTINEL-2 SETTINGS
# ─────────────────────────────────────────────────────────────────────────────

# Surface Reflectance harmonised collection (Best for NDVI)
S2_COLLECTION = "COPERNICUS/S2_SR_HARMONIZED"

# Default maximum cloud cover percentage to filter images
DEFAULT_MAX_CLOUD_COVER = 20  # %

# Sentinel-2 band names used for NDVI
BAND_RED = "B4"   # Red   -- 665 nm
BAND_NIR = "B8"   # NIR   -- 842 nm
BAND_QA  = "QA60" # Cloud quality assessment band
BAND_BLUE = "B2"  # Blue  -- 490 nm  (used in EVI)
BAND_SWIR = "B11" # SWIR  -- 1610 nm (used in NDWI water stress)

SAVI_L_FACTOR = 0.5  # Soil adjustment factor for SAVI (0=dense, 1=sparse)

# ─────────────────────────────────────────────────────────────────────────────
# NDVI HEALTH THRESHOLDS
# ─────────────────────────────────────────────────────────────────────────────

NDVI_THRESHOLDS = {
    "healthy":    0.5,   # NDVI ≥ 0.5  → Healthy, dense vegetation
    "moderate":   0.3,   # 0.3 ≤ NDVI < 0.5 → Moderate stress
    # NDVI < 0.3          → Unhealthy / sparse / bare soil
}

# Health category labels, colors, and emojis
HEALTH_CATEGORIES = {
    "healthy":   {"label": "Healthy Vegetation", "color": "#1a9850", "emoji": "🟢"},
    "moderate":  {"label": "Moderate Stress",     "color": "#fdae61", "emoji": "🟡"},
    "unhealthy": {"label": "Unhealthy / Bare Soil","color": "#d73027","emoji": "🔴"},
    "no_data":   {"label": "No Data",             "color": "#808080", "emoji": "⬜"},
}

# ─────────────────────────────────────────────────────────────────────────────
# NDVI VISUALIZATION PARAMETERS
# ─────────────────────────────────────────────────────────────────────────────

# Color palette: Red → Orange → Yellow → Light Green → Dark Green
NDVI_PALETTE = [
    "#d73027",  # deep red     — very low / bare soil
    "#f46d43",  # orange-red
    "#fdae61",  # orange
    "#fee08b",  # yellow
    "#d9ef8b",  # yellow-green
    "#a6d96a",  # light green
    "#66bd63",  # green
    "#1a9850",  # dark green   — dense healthy vegetation
]

NDVI_VIS_PARAMS = {
    "min": -0.2,
    "max":  0.8,
    "palette": NDVI_PALETTE,
}

# Unhealthy zone overlay (semi-transparent red)
UNHEALTHY_VIS_PARAMS = {
    "min": 0,
    "max": 1,
    "palette": ["00000000", "FF000099"],
}

# ─────────────────────────────────────────────────────────────────────────────
# MAP SETTINGS
# ─────────────────────────────────────────────────────────────────────────────

MAP_ZOOM          = 15
MAP_HEIGHT_PX     = 520
FIELD_BORDER_COLOR = "#FFD700"  # Gold
FIELD_BORDER_WIDTH = 3
