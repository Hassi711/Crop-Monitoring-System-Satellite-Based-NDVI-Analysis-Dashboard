"""
ndvi_analysis.py — Crop health analysis built on top of NDVI imagery
Handles: health classification, temporal series, unhealthy zone detection,
         pixel percentage breakdown, and trend computation.
"""

import ee
import pandas as pd

from config import NDVI_THRESHOLDS, HEALTH_CATEGORIES
from gee_utils import compute_ndvi


# ─────────────────────────────────────────────────────────────────────────────
# HEALTH CLASSIFICATION
# ─────────────────────────────────────────────────────────────────────────────

def classify_ndvi(ndvi_value: float | None) -> dict:
    """
    Classify a scalar NDVI value into a crop health category.

    Rules (from config.NDVI_THRESHOLDS):
      - NDVI ≥ 0.5  → Healthy
      - 0.3 ≤ NDVI < 0.5 → Moderate stress
      - NDVI < 0.3  → Unhealthy / bare soil
      - None / NaN  → No data

    Args:
        ndvi_value: Float NDVI score or None.

    Returns:
        Dict with keys: category, label, color, emoji.
    """
    if ndvi_value is None or ndvi_value != ndvi_value:  # catches NaN
        cat = "no_data"
    elif ndvi_value >= NDVI_THRESHOLDS["healthy"]:
        cat = "healthy"
    elif ndvi_value >= NDVI_THRESHOLDS["moderate"]:
        cat = "moderate"
    else:
        cat = "unhealthy"

    return {"category": cat, **HEALTH_CATEGORIES[cat]}


# ─────────────────────────────────────────────────────────────────────────────
# TEMPORAL NDVI SERIES
# ─────────────────────────────────────────────────────────────────────────────

def get_temporal_ndvi(
    collection: ee.ImageCollection,
    geometry: ee.Geometry,
) -> pd.DataFrame:
    """
    Compute mean NDVI for every image in the collection.

    Each row = one Sentinel-2 acquisition date over the field.
    Useful for tracking vegetation changes through time.

    Args:
        collection: Filtered Sentinel-2 collection (cloud-masked).
        geometry:   Field boundary geometry.

    Returns:
        DataFrame sorted by date with columns:
          date (datetime), mean_ndvi (float), cloud_pct (float).
        Returns an empty DataFrame if no valid data found.
    """
    def image_to_feature(image: ee.Image) -> ee.Feature:
        """Inner function: reduce one image to a {date, mean_ndvi} feature."""
        ndvi = compute_ndvi(image)

        mean_ndvi = ndvi.reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=geometry,
            scale=10,
            maxPixels=1e9,
            bestEffort=True,
        ).get("NDVI")

        acq_date = ee.Date(image.get("system:time_start")).format("YYYY-MM-dd")
        cloud_pct = image.get("CLOUDY_PIXEL_PERCENTAGE")

        return ee.Feature(None, {
            "date":      acq_date,
            "mean_ndvi": mean_ndvi,
            "cloud_pct": cloud_pct,
        })

    # Map over collection and pull plain Python list
    features = (
        collection.map(image_to_feature)
                  .getInfo()["features"]
    )

    # Parse into rows — skip images where NDVI couldn't be computed
    rows = []
    for feat in features:
        props = feat["properties"]
        ndvi_val = props.get("mean_ndvi")
        if ndvi_val is not None:
            rows.append({
                "date":      props["date"],
                "mean_ndvi": round(float(ndvi_val), 4),
                "cloud_pct": round(float(props.get("cloud_pct") or 0), 1),
            })

    if not rows:
        return pd.DataFrame(columns=["date", "mean_ndvi", "cloud_pct"])

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


# ─────────────────────────────────────────────────────────────────────────────
# UNHEALTHY ZONE DETECTION
# ─────────────────────────────────────────────────────────────────────────────

def detect_unhealthy_zones(
    ndvi_image: ee.Image,
    geometry: ee.Geometry,
) -> ee.Image:
    """
    Flag pixels with NDVI below the stress threshold as "unhealthy".

    Threshold: NDVI < 0.3  (from config.NDVI_THRESHOLDS["moderate"])

    Args:
        ndvi_image: Median NDVI ee.Image clipped to the field.
        geometry:   Field boundary for final clip.

    Returns:
        Binary ee.Image: 1 = unhealthy, 0 = healthy. Clipped to field.
    """
    threshold = NDVI_THRESHOLDS["moderate"]
    return ndvi_image.lt(threshold).clip(geometry)


# ─────────────────────────────────────────────────────────────────────────────
# HEALTH PERCENTAGE BREAKDOWN
# ─────────────────────────────────────────────────────────────────────────────

def compute_health_percentages(
    ndvi_image: ee.Image,
    geometry: ee.Geometry,
) -> dict:
    """
    Calculate what % of the field falls into each health category.

    Uses pixel-count sums at 10 m resolution.  Masking ensures
    only valid (non-cloudy) pixels are counted.

    Args:
        ndvi_image: Median NDVI ee.Image (field-clipped).
        geometry:   Field boundary geometry.

    Returns:
        Dict: {"healthy": %, "moderate": %, "unhealthy": %}.
        Values sum to ~100 (small rounding differences possible).
    """
    healthy_thresh  = NDVI_THRESHOLDS["healthy"]
    moderate_thresh = NDVI_THRESHOLDS["moderate"]

    # Create binary masks for each category
    mask_healthy  = ndvi_image.gte(healthy_thresh)
    mask_moderate = ndvi_image.gte(moderate_thresh).And(ndvi_image.lt(healthy_thresh))
    mask_unhealthy = ndvi_image.lt(moderate_thresh)
    mask_all      = ndvi_image.gte(-1)             # all valid pixels

    def pixel_count(mask: ee.Image) -> float:
        """Sum the binary mask (= number of valid pixels in category)."""
        result = mask.reduceRegion(
            reducer=ee.Reducer.sum(),
            geometry=geometry,
            scale=10,
            maxPixels=1e9,
            bestEffort=True,
        ).get("NDVI").getInfo()
        return float(result) if result is not None else 0.0

    total      = pixel_count(mask_all)
    n_healthy  = pixel_count(mask_healthy)
    n_moderate = pixel_count(mask_moderate)
    n_unhealthy = pixel_count(mask_unhealthy)

    if total <= 0:
        return {"healthy": 0.0, "moderate": 0.0, "unhealthy": 0.0}

    return {
        "healthy":   round((n_healthy   / total) * 100, 1),
        "moderate":  round((n_moderate  / total) * 100, 1),
        "unhealthy": round((n_unhealthy / total) * 100, 1),
    }


# ─────────────────────────────────────────────────────────────────────────────
# TREND ANALYSIS
# ─────────────────────────────────────────────────────────────────────────────

def get_ndvi_change(
    collection: ee.ImageCollection,
    geometry: ee.Geometry,
) -> dict:
    """
    Compute the NDVI change between the first and last satellite pass.

    Helps answer: "Is my crop improving or declining over the period?"

    Args:
        collection: Filtered Sentinel-2 collection (≥ 2 images needed).
        geometry:   Field boundary geometry.

    Returns:
        Dict with keys: first_ndvi, last_ndvi, change (float), trend (str).
    """
    sorted_asc  = collection.sort("system:time_start")
    sorted_desc = collection.sort("system:time_start", False)

    first_img = sorted_asc.first()
    last_img  = sorted_desc.first()

    def mean_ndvi(image: ee.Image) -> float | None:
        ndvi = compute_ndvi(image)
        result = ndvi.reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=geometry,
            scale=10,
            maxPixels=1e9,
            bestEffort=True,
        ).get("NDVI").getInfo()
        return float(result) if result is not None else None

    first_val = mean_ndvi(first_img)
    last_val  = mean_ndvi(last_img)

    if first_val is None or last_val is None:
        return {
            "first_ndvi": None,
            "last_ndvi":  None,
            "change":     None,
            "trend":      "⬜ No data",
        }

    change = last_val - first_val

    if change > 0.05:
        trend = "📈 Improving"
    elif change < -0.05:
        trend = "📉 Declining"
    else:
        trend = "➡️ Stable"

    return {
        "first_ndvi": round(first_val, 4),
        "last_ndvi":  round(last_val,  4),
        "change":     round(change,    4),
        "trend":      trend,
    }
