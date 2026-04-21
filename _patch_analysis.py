"""
Append three new analysis functions to ndvi_analysis.py:
  - get_multi_index_stats   (NDVI / EVI / SAVI / NDWI in one GEE call)
  - get_historical_baseline (same window, prior 2 years)
  - compute_zone_stats      (3x3 field grid, one reduceRegions call)
"""

NEW_CODE = '''

# =============================================================================
# MULTI-INDEX VEGETATION ANALYSIS
# =============================================================================

def get_multi_index_stats(
    collection: ee.ImageCollection,
    geometry: ee.Geometry,
) -> dict:
    """
    Compute mean NDVI, EVI, SAVI and NDWI from the collection median.

    All four indices come from a single server-side reduceRegion call
    on a stacked multi-band image, so latency is equivalent to one query.

    Indices:
      NDVI  = (NIR-RED)/(NIR+RED)                  -- overall greenness
      EVI   = 2.5*(NIR-RED)/(NIR+6*RED-7.5*BLUE+1) -- dense canopy, less soil
      SAVI  = 1.5*(NIR-RED)/(NIR+RED+0.5)          -- sparse/young crops
      NDWI  = (NIR-SWIR)/(NIR+SWIR)                -- water stress (-1=dry)

    Args:
        collection: Cloud-masked, scaled Sentinel-2 collection.
        geometry:   Field boundary geometry.

    Returns:
        Dict with float keys NDVI, EVI, SAVI, NDWI (or None if no data).
    """
    median = collection.median().clip(geometry)

    nir  = median.select("B8")
    red  = median.select("B4")
    blue = median.select("B2")
    swir = median.select("B11")

    ndvi = nir.subtract(red).divide(nir.add(red)).rename("NDVI")

    evi = (
        nir.subtract(red).multiply(2.5)
           .divide(
               nir.add(red.multiply(6)).subtract(blue.multiply(7.5)).add(1)
           )
           .rename("EVI")
    )

    savi = (
        nir.subtract(red).multiply(1.5)
           .divide(nir.add(red).add(0.5))
           .rename("SAVI")
    )

    ndwi = nir.subtract(swir).divide(nir.add(swir)).rename("NDWI")

    stacked = ndvi.addBands(evi).addBands(savi).addBands(ndwi)

    raw = stacked.reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=geometry,
        scale=10,
        maxPixels=1e9,
        bestEffort=True,
    ).getInfo()

    return {
        k: round(float(v), 4) if v is not None else None
        for k, v in raw.items()
    }


# =============================================================================
# HISTORICAL BASELINE FOR ANOMALY DETECTION
# =============================================================================

def get_historical_baseline(
    geometry: ee.Geometry,
    start_date: str,
    end_date: str,
    max_cloud_cover: int = 20,
) -> pd.DataFrame:
    """
    Retrieve NDVI for the same calendar window over the previous 2 years.

    This provides a seasonal baseline to detect anomalies.
    Example: if the current period is 2024-03-20 to 2024-04-19,
    this fetches 2023-03-20..04-19 and 2022-03-20..04-19.

    Args:
        geometry:        Field boundary.
        start_date:      Current period start ("YYYY-MM-DD").
        end_date:        Current period end   ("YYYY-MM-DD").
        max_cloud_cover: Cloud filter threshold (same as main query).

    Returns:
        DataFrame with columns: year (int), mean_ndvi (float).
        Empty DataFrame if no historical imagery is found.
    """
    from datetime import datetime, timedelta
    from gee_utils import get_sentinel2_collection

    fmt     = "%Y-%m-%d"
    start_d = datetime.strptime(start_date, fmt)
    end_d   = datetime.strptime(end_date,   fmt)

    all_rows = []

    for years_back in [1, 2]:
        delta   = timedelta(days=365 * years_back)
        h_start = (start_d - delta).strftime(fmt)
        h_end   = (end_d   - delta).strftime(fmt)

        try:
            col = get_sentinel2_collection(
                h_start, h_end, geometry, max_cloud_cover
            )

            def _to_feat(image):
                ndvi_img = compute_ndvi(image)
                val = ndvi_img.reduceRegion(
                    reducer=ee.Reducer.mean(),
                    geometry=geometry,
                    scale=10,
                    bestEffort=True,
                ).get("NDVI")
                d = ee.Date(image.get("system:time_start")).format("YYYY-MM-dd")
                return ee.Feature(None, {"date": d, "mean_ndvi": val})

            feats = col.map(_to_feat).getInfo()["features"]
            for feat in feats:
                props = feat["properties"]
                if props.get("mean_ndvi") is not None:
                    all_rows.append({
                        "year":      start_d.year - years_back,
                        "mean_ndvi": round(float(props["mean_ndvi"]), 4),
                    })
        except Exception:
            pass  # silently degrade if no imagery for that year

    return pd.DataFrame(all_rows) if all_rows else pd.DataFrame()


# =============================================================================
# FIELD ZONE ANALYSIS (3x3 GRID)
# =============================================================================

def compute_zone_stats(
    ndvi_image: ee.Image,
    geometry: ee.Geometry,
) -> pd.DataFrame:
    """
    Divide the field bounding box into a 3x3 grid and compute NDVI per zone.

    Uses ee.Image.reduceRegions for a single efficient server-side call.
    Zone naming convention:
      rows: South (row 0), Center (row 1), North (row 2)
      cols: West  (col 0), Center (col 1), East  (col 2)

    Args:
        ndvi_image: Clipped median NDVI ee.Image.
        geometry:   Field boundary (bounding box derived from FIELD_COORDINATES).

    Returns:
        DataFrame with columns:
          zone_id, row, col, row_label, col_label, mean_ndvi.
    """
    from config import FIELD_COORDINATES

    lats = [c[0] for c in FIELD_COORDINATES]
    lons = [c[1] for c in FIELD_COORDINATES]

    min_lat, max_lat = min(lats), max(lats)
    min_lon, max_lon = min(lons), max(lons)

    lat_step = (max_lat - min_lat) / 3
    lon_step = (max_lon - min_lon) / 3

    row_labels = ["South", "Center", "North"]
    col_labels = ["West",  "Center", "East" ]

    zone_feats = []
    for r in range(3):
        for c in range(3):
            lat1 = min_lat + r * lat_step
            lat2 = lat1 + lat_step
            lon1 = min_lon + c * lon_step
            lon2 = lon1 + lon_step
            zone_geom = ee.Geometry.Rectangle([lon1, lat1, lon2, lat2])
            zone_feats.append(ee.Feature(zone_geom, {
                "zone_id":   r * 3 + c,
                "row":       r,
                "col":       c,
                "row_label": row_labels[r],
                "col_label": col_labels[c],
            }))

    zone_fc = ee.FeatureCollection(zone_feats)
    reduced = ndvi_image.rename("NDVI").reduceRegions(
        collection=zone_fc,
        reducer=ee.Reducer.mean(),
        scale=10,
    )

    out_rows = []
    for feat in reduced.getInfo()["features"]:
        p   = feat["properties"]
        val = p.get("mean")
        out_rows.append({
            "zone_id":   int(p["zone_id"]),
            "row":       int(p["row"]),
            "col":       int(p["col"]),
            "row_label": p["row_label"],
            "col_label": p["col_label"],
            "mean_ndvi": round(float(val), 4) if val is not None else None,
        })

    return (
        pd.DataFrame(out_rows)
          .sort_values("zone_id")
          .reset_index(drop=True)
    )
'''

with open("ndvi_analysis.py", "a", encoding="utf-8") as f:
    f.write(NEW_CODE)

# Quick syntax check
import ast
with open("ndvi_analysis.py", encoding="utf-8") as f:
    src = f.read()
ast.parse(src)
print("ndvi_analysis.py: syntax OK, appended successfully")
