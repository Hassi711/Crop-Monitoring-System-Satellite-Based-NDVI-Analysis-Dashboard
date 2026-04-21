"""
gee_utils.py — Google Earth Engine utility functions
Handles: authentication, Sentinel-2 loading, cloud masking, NDVI computation
"""

import ee
import streamlit as st
from config import (
    FIELD_COORDINATES, S2_COLLECTION, BAND_RED, BAND_NIR, BAND_QA,
    NDVI_VIS_PARAMS, NDVI_THRESHOLDS
)


# ─────────────────────────────────────────────────────────────────────────────
# INITIALISATION
# ─────────────────────────────────────────────────────────────────────────────

def initialize_gee(project_id: str = None) -> tuple[bool, str]:
    """
    Initialise Google Earth Engine.

    Assumes the user has already run `earthengine authenticate` once
    in their terminal.  The OAuth token is cached locally by the CLI,
    so subsequent calls only need `ee.Initialize()`.

    Args:
        project_id: GEE Cloud project ID (e.g. "my-gee-project").
                    Leave blank to use the default project.

    Returns:
        (True, "") on success, (False, error_message) on failure.
    """
    try:
        if project_id and project_id.strip():
            ee.Initialize(project=project_id.strip())
        else:
            ee.Initialize()
        return True, ""
    except ee.EEException as exc:
        return False, str(exc)
    except Exception as exc:
        return False, str(exc)


# ─────────────────────────────────────────────────────────────────────────────
# GEOMETRY
# ─────────────────────────────────────────────────────────────────────────────

def get_field_geometry() -> ee.Geometry:
    """
    Build a GEE Polygon from FIELD_COORDINATES.

    Our config stores [latitude, longitude] pairs; GEE expects
    [longitude, latitude] — so we swap them here.

    Returns:
        ee.Geometry.Polygon representing the field boundary.
    """
    gee_coords = [[lon, lat] for lat, lon in FIELD_COORDINATES]
    return ee.Geometry.Polygon([gee_coords])


# ─────────────────────────────────────────────────────────────────────────────
# CLOUD MASKING
# ─────────────────────────────────────────────────────────────────────────────

def mask_clouds_s2(image: ee.Image) -> ee.Image:
    """
    Remove clouds and cirrus from a Sentinel-2 SR image.

    The QA60 band encodes:
      - Bit 10: Opaque clouds
      - Bit 11: Cirrus clouds

    Both bits must be 0 for a pixel to be considered clear.
    Reflectance values are also scaled from [0, 10 000] → [0, 1].

    Args:
        image: Raw Sentinel-2 ee.Image from the SR collection.

    Returns:
        Cloud-masked and scaled ee.Image.
    """
    qa = image.select(BAND_QA)

    cloud_bit  = 1 << 10
    cirrus_bit = 1 << 11

    # Both flags = 0 means the pixel is clear
    clear_mask = (
        qa.bitwiseAnd(cloud_bit).eq(0)
        .And(qa.bitwiseAnd(cirrus_bit).eq(0))
    )

    # Scale reflectance values (DN ÷ 10 000) and apply clear mask
    return (
        image.divide(10000)
             .updateMask(clear_mask)
             .copyProperties(image, image.propertyNames())
    )


# ─────────────────────────────────────────────────────────────────────────────
# COLLECTION LOADING
# ─────────────────────────────────────────────────────────────────────────────

def get_sentinel2_collection(
    start_date: str,
    end_date: str,
    geometry: ee.Geometry,
    max_cloud_cover: int = 20,
) -> ee.ImageCollection:
    """
    Load cloud-filtered Sentinel-2 SR imagery for the field.

    Processing pipeline:
      1. Spatially filter to the field bounding box.
      2. Filter by date range.
      3. Filter by scene-level cloud cover percentage.
      4. Apply per-pixel cloud mask and scale reflectance.

    Args:
        start_date:      "YYYY-MM-DD" string.
        end_date:        "YYYY-MM-DD" string.
        geometry:        Field boundary ee.Geometry.
        max_cloud_cover: Maximum allowed cloud cover % (default 20).

    Returns:
        Filtered ee.ImageCollection ready for NDVI computation.
    """
    collection = (
        ee.ImageCollection(S2_COLLECTION)
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_cloud_cover))
        .map(mask_clouds_s2)
    )
    return collection


def get_collection_size(collection: ee.ImageCollection) -> int:
    """Return the number of images in an ee.ImageCollection."""
    return int(collection.size().getInfo())


def get_image_dates(collection: ee.ImageCollection) -> list[str]:
    """
    Extract sorted unique acquisition dates from the collection.

    Returns:
        List of date strings in "YYYY-MM-DD" format.
    """
    def extract_date(img):
        date_str = ee.Date(img.get("system:time_start")).format("YYYY-MM-dd")
        return img.set("date_str", date_str)

    date_list = (
        collection.map(extract_date)
                  .aggregate_array("date_str")
                  .getInfo()
    )
    return sorted(set(date_list))


# ─────────────────────────────────────────────────────────────────────────────
# NDVI COMPUTATION
# ─────────────────────────────────────────────────────────────────────────────

def compute_ndvi(image: ee.Image) -> ee.Image:
    """
    Compute NDVI for a single Sentinel-2 image.

    Formula:
        NDVI = (NIR − RED) / (NIR + RED)
              = (B8  − B4)  / (B8  + B4)

    Values range from -1 (water/no vegetation) to +1 (dense vegetation).
    Healthy crops typically show NDVI > 0.5.

    Args:
        image: Cloud-masked, scaled Sentinel-2 ee.Image.

    Returns:
        Single-band ee.Image named "NDVI", with timestamp preserved.
    """
    nir  = image.select(BAND_NIR)   # B8 — Near-Infrared (842 nm)
    red  = image.select(BAND_RED)   # B4 — Red           (665 nm)

    ndvi = (
        nir.subtract(red)
           .divide(nir.add(red))
           .rename("NDVI")
    )

    # Preserve acquisition time for temporal analysis
    return ndvi.copyProperties(image, ["system:time_start"])


def get_median_ndvi(
    collection: ee.ImageCollection,
    geometry: ee.Geometry,
) -> ee.Image:
    """
    Compute a single composite NDVI image using the median of all images.

    Using median (vs. mean) minimises residual cloud artefacts and
    provides a robust summary of vegetation status over the period.

    Args:
        collection: Filtered Sentinel-2 collection.
        geometry:   Field boundary to clip to.

    Returns:
        Median NDVI ee.Image clipped to the field boundary.
    """
    ndvi_col = collection.map(compute_ndvi)
    return ndvi_col.median().clip(geometry)


# ─────────────────────────────────────────────────────────────────────────────
# STATISTICS
# ─────────────────────────────────────────────────────────────────────────────

def get_ndvi_stats(
    ndvi_image: ee.Image,
    geometry: ee.Geometry,
) -> dict:
    """
    Compute per-field NDVI statistics (mean, min, max, stdDev).

    Uses a 10 m pixel scale matching Sentinel-2 native resolution.
    bestEffort=True prevents errors on small fields.

    Args:
        ndvi_image: Single-band NDVI ee.Image.
        geometry:   Field boundary geometry.

    Returns:
        Dict with keys: NDVI_mean, NDVI_min, NDVI_max, NDVI_stdDev.
    """
    reducer = (
        ee.Reducer.mean()
          .combine(ee.Reducer.min(),    sharedInputs=True)
          .combine(ee.Reducer.max(),    sharedInputs=True)
          .combine(ee.Reducer.stdDev(), sharedInputs=True)
    )

    stats = ndvi_image.reduceRegion(
        reducer=reducer,
        geometry=geometry,
        scale=10,
        maxPixels=1e9,
        bestEffort=True,
    )

    return stats.getInfo()  # Returns a plain Python dict
