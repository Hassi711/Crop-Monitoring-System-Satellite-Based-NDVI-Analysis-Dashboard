"""
app.py — Crop Monitoring System (Streamlit Dashboard)
Field: Chak 7-11/L, Lahorianwala, District Sahiwal, Punjab, Pakistan

Run with:
    streamlit run app.py
"""

import ee
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta

# ── local modules ─────────────────────────────────────────────────────────────
from config import (
    FIELD_INFO, DEFAULT_START_DATE, DEFAULT_END_DATE,
    DEFAULT_MAX_CLOUD_COVER, FIELD_CENTER, NDVI_THRESHOLDS,
    GEE_PROJECT_ID,
)
from gee_utils import (
    initialize_gee, get_field_geometry,
    get_sentinel2_collection, get_collection_size,
    get_median_ndvi, get_ndvi_stats, get_image_dates,
)
from ndvi_analysis import (
    get_temporal_ndvi, detect_unhealthy_zones,
    compute_health_percentages, get_ndvi_change, classify_ndvi,
)
from visualization import (
    create_ndvi_map, create_ndvi_gauge,
    create_health_donut, create_temporal_chart,
    stat_card_html,
)

# ─────────────────────────────────────────────────────────────────────────────
# PAGE CONFIG  (must be first Streamlit call)
# ─────────────────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="🌾 Crop Monitor | Sahiwal, Pakistan",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get help": "https://developers.google.com/earth-engine",
        "About": "Crop Monitoring System using Sentinel-2 NDVI Analysis",
    },
)

# ─────────────────────────────────────────────────────────────────────────────
# CUSTOM CSS — premium dark theme
# ─────────────────────────────────────────────────────────────────────────────

st.markdown("""
<style>
/* ── Google Font ─────────────────────────────────────────── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

/* ── Root Variables ──────────────────────────────────────── */
:root {
    --bg-primary:   #0d1117;
    --bg-secondary: #161b22;
    --bg-card:      #1c2333;
    --border:       #30363d;
    --text-primary: #e6edf3;
    --text-muted:   #8b949e;
    --accent-cyan:  #00d4aa;
    --accent-gold:  #f0b429;
    --accent-green: #1a9850;
}

/* ── Global override ─────────────────────────────────────── */
html, body, [class*="css"] {
    font-family: 'Inter', sans-serif !important;
    background-color: var(--bg-primary) !important;
    color: var(--text-primary) !important;
}

/* ── App container ───────────────────────────────────────── */
.block-container {
    padding: 1.5rem 2rem 3rem !important;
    max-width: 1400px;
}

/* ── Hero banner ─────────────────────────────────────────── */
.hero-banner {
    background: linear-gradient(135deg, #0d2137 0%, #0a1628 40%, #061020 100%);
    border: 1px solid #1e3a5f;
    border-radius: 16px;
    padding: 30px 36px;
    margin-bottom: 24px;
    position: relative;
    overflow: hidden;
}
.hero-banner::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0; height: 3px;
    background: linear-gradient(90deg, #00d4aa, #00a8ff, #1a9850, #f0b429);
    border-radius: 16px 16px 0 0;
}
.hero-title {
    font-size: 28px;
    font-weight: 700;
    background: linear-gradient(90deg, #00d4aa, #00a8ff);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin: 0 0 4px 0;
}
.hero-sub {
    font-size: 14px;
    color: #8b949e;
    margin: 0;
}
.hero-badge {
    display: inline-block;
    background: rgba(0,212,170,0.12);
    border: 1px solid rgba(0,212,170,0.3);
    border-radius: 20px;
    padding: 3px 12px;
    font-size: 11px;
    color: #00d4aa;
    font-weight: 600;
    letter-spacing: 0.5px;
    margin-top: 10px;
}

/* ── Sidebar style ───────────────────────────────────────── */
section[data-testid="stSidebar"] {
    background-color: #111827 !important;
    border-right: 1px solid #30363d;
}
section[data-testid="stSidebar"] .block-container {
    padding: 1rem 1rem !important;
}

/* ── Sidebar section headers ─────────────────────────────── */
.sidebar-section {
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1.5px;
    color: #00d4aa;
    text-transform: uppercase;
    margin: 20px 0 8px 0;
    padding-bottom: 4px;
    border-bottom: 1px solid #1e3a2e;
}

/* ── Tab bar ─────────────────────────────────────────────── */
.stTabs [data-baseweb="tab-list"] {
    background-color: var(--bg-secondary) !important;
    border-radius: 10px;
    padding: 4px;
    gap: 4px;
    border: 1px solid var(--border);
}
.stTabs [data-baseweb="tab"] {
    background: transparent !important;
    color: var(--text-muted) !important;
    border-radius: 8px;
    font-weight: 500;
    font-size: 14px;
    padding: 8px 18px;
    border: none !important;
}
.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, #0d2137, #0a3055) !important;
    color: #00d4aa !important;
    border: 1px solid #1e3a5f !important;
}

/* ── Buttons ─────────────────────────────────────────────── */
div.stButton > button {
    background: linear-gradient(135deg, #00d4aa, #00a8ff);
    color: #0d1117;
    font-weight: 700;
    font-size: 14px;
    border: none;
    border-radius: 8px;
    padding: 10px 0;
    width: 100%;
    transition: all 0.2s ease;
    letter-spacing: 0.3px;
}
div.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 20px rgba(0,212,170,0.35);
}

/* ── Metrics ─────────────────────────────────────────────── */
[data-testid="stMetric"] {
    background: var(--bg-secondary);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 14px 16px;
}

/* ── Info/warning/error boxes ────────────────────────────── */
.stAlert {
    border-radius: 10px !important;
    border: 1px solid #30363d !important;
}

/* ── Spinner colour ──────────────────────────────────────── */
.stSpinner > div > div {
    border-top-color: #00d4aa !important;
}

/* ── Divider spacing ─────────────────────────────────────── */
hr {
    border-color: #21262d !important;
    margin: 16px 0 !important;
}

/* ── Section header pill ─────────────────────────────────── */
.section-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: rgba(0,212,170,0.08);
    border: 1px solid rgba(0,212,170,0.2);
    border-radius: 20px;
    padding: 4px 14px;
    font-size: 13px;
    font-weight: 600;
    color: #00d4aa;
    margin-bottom: 14px;
}
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# GEE INITIALISATION (cached for session lifetime)
# ─────────────────────────────────────────────────────────────────────────────

def cached_init_gee(project_id: str) -> tuple[bool, str]:
    """Initialise GEE — not cached so failures can be retried on next run."""
    # Reset any existing EE state before re-initialising
    try:
        import ee
        ee.data._credentials = None  # type: ignore[attr-defined]
    except Exception:
        pass
    return initialize_gee(project_id)


# ─────────────────────────────────────────────────────────────────────────────
# HERO BANNER
# ─────────────────────────────────────────────────────────────────────────────

def render_hero():
    st.markdown("""
    <div class="hero-banner">
      <div style="display:flex;align-items:center;gap:14px">
        <span style="font-size:42px">🌾</span>
        <div>
          <p class="hero-title">Crop Monitoring System</p>
          <p class="hero-sub">
            Sentinel-2 Satellite Imagery · NDVI Analysis · Real-time crop health detection
          </p>
          <span class="hero-badge">📍 Chak 7-11/L, Lahorianwala · District Sahiwal, Punjab, Pakistan</span>
        </div>
      </div>
    </div>
    """, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────────────────────

def render_sidebar() -> dict:
    """
    Render the control sidebar and return user-selected parameters.

    Returns:
        Dict with keys: project_id, start_date, end_date,
                        max_cloud, run_analysis.
    """
    with st.sidebar:
        st.markdown("### ⚙️ Control Panel")
        st.markdown("---")

        # ── GEE Authentication ────────────────────────────────────────────────
        st.markdown('<p class="sidebar-section">🔑 Earth Engine</p>', unsafe_allow_html=True)

        project_id = st.text_input(
            "GEE Project ID",
            value=GEE_PROJECT_ID,
            help=(
                "Your Google Earth Engine Cloud Project ID.\n\n"
                "Find it at: https://code.earthengine.google.com/\n"
                "(top-right dropdown → project name)"
            ),
        )

        with st.expander("🔐 Haven't authenticated yet?"):
            st.markdown("""
            **One-time setup — run in your terminal:**
            ```bash
            earthengine authenticate
            ```
            A browser window will open. Sign in with your Google account,
            grant access, then come back here and click **Run Analysis**.
            """)

        # ── Date range ────────────────────────────────────────────────────────
        st.markdown('<p class="sidebar-section">📅 Date Range</p>', unsafe_allow_html=True)

        start_date = st.date_input(
            "Start Date",
            value=DEFAULT_START_DATE,
            max_value=datetime.today(),
            help="Sentinel-2 revisit frequency is ~5 days.",
        )
        end_date = st.date_input(
            "End Date",
            value=DEFAULT_END_DATE,
            max_value=datetime.today(),
        )

        if start_date >= end_date:
            st.error("⚠️ Start date must be before end date.")

        # ── Cloud cover threshold ─────────────────────────────────────────────
        st.markdown('<p class="sidebar-section">☁️ Cloud Cover</p>', unsafe_allow_html=True)

        max_cloud = st.slider(
            "Maximum cloud cover (%)",
            min_value=0,
            max_value=100,
            value=DEFAULT_MAX_CLOUD_COVER,
            step=5,
            help=(
                "Images with more cloud cover than this threshold are excluded.\n"
                "Lower = cleaner images but fewer passes.\n"
                "Increase if no images are found."
            ),
        )

        st.markdown("---")

        # ── Run button ────────────────────────────────────────────────────────
        run = st.button("🚀 Run Analysis", use_container_width=True)

        st.markdown("---")

        # ── Field info summary ────────────────────────────────────────────────
        st.markdown('<p class="sidebar-section">📋 Field Summary</p>', unsafe_allow_html=True)
        st.markdown(f"""
        | Detail | Value |
        |--------|-------|
        | **Location** | Chak 7-11/L |
        | **District** | {FIELD_INFO['district']} |
        | **Area** | {FIELD_INFO['area_hectares']} ha / {FIELD_INFO['area_acres']} acres |
        | **Sensor** | Sentinel-2 SR |
        | **Red band** | B4 (665 nm) |
        | **NIR band** | B8 (842 nm) |
        | **Resolution** | 10 m/pixel |
        """)

    return {
        "project_id": project_id,
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date":   end_date.strftime("%Y-%m-%d"),
        "max_cloud":  max_cloud,
        "run":        run,
    }


# ─────────────────────────────────────────────────────────────────────────────
# WELCOME / INSTRUCTION SCREEN (shown before first run)
# ─────────────────────────────────────────────────────────────────────────────

def render_welcome():
    col1, col2, col3 = st.columns([1, 1, 1])

    cards = [
        ("🛰️", "Sentinel-2 Data",
         "Loads real satellite imagery from Google Earth Engine's archive."),
        ("📊", "NDVI Computation",
         "Calculates vegetation health index using NIR and Red bands."),
        ("🗺️", "Interactive Map",
         "Visualises crop health with colour-coded overlays on a satellite basemap."),
    ]

    for col, (icon, title, desc) in zip([col1, col2, col3], cards):
        with col:
            st.markdown(f"""
            <div style="
                background: linear-gradient(135deg,#161b22,#1c2333);
                border:1px solid #30363d;
                border-radius:12px;
                padding:24px;
                text-align:center;
                height:180px;
            ">
              <div style="font-size:36px;margin-bottom:10px">{icon}</div>
              <p style="font-weight:600;font-size:15px;color:#e6edf3;margin:0 0 8px">{title}</p>
              <p style="font-size:13px;color:#8b949e;margin:0;line-height:1.5">{desc}</p>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    st.info(
        "**👈 To get started:**\n\n"
        "1. Enter your **GEE Project ID** in the sidebar (or leave blank for default project)\n"
        "2. Adjust the **date range** if needed  (default: last 30 days)\n"
        "3. Click **🚀 Run Analysis**"
    )

    with st.expander("💡 What is NDVI?"):
        st.markdown("""
        **Normalized Difference Vegetation Index (NDVI)** measures plant health using satellite data.

        | NDVI Range | Meaning |
        |-----------|---------|
        | **≥ 0.5** | 🟢 Healthy, dense vegetation |
        | **0.3 – 0.5** | 🟡 Moderate stress or sparse growth |
        | **< 0.3** | 🔴 Unhealthy, bare soil or water |

        **Formula:**  `NDVI = (NIR − Red) / (NIR + Red)`

        Healthy plants absorb red light for photosynthesis and reflect near-infrared light strongly.
        This difference creates a measurable "greenness" score.
        """)


# ─────────────────────────────────────────────────────────────────────────────
# RESULTS DISPLAY
# ─────────────────────────────────────────────────────────────────────────────

def render_results(params: dict):
    """
    Run the full analysis pipeline and render all result tabs.

    Args:
        params: Dict from render_sidebar() with project_id, dates, etc.
    """
    # ── Step 1: Initialise GEE ────────────────────────────────────────────────
    with st.spinner("🔌 Connecting to Google Earth Engine…"):
        ok, err = cached_init_gee(params["project_id"])

    if not ok:
        st.error(
            f"**GEE Initialisation failed.**\n\n"
            f"Error: `{err}`\n\n"
            "**Fix:** Open your terminal and run:\n"
            "```\nearthengine authenticate\n```\n"
            "Then reload this page and try again."
        )
        return

    st.success("✅ Connected to Google Earth Engine")

    # ── Step 2: Define field geometry ─────────────────────────────────────────
    geometry = get_field_geometry()

    # ── Step 3: Load Sentinel-2 collection ────────────────────────────────────
    with st.spinner("🛰️ Searching for Sentinel-2 imagery…"):
        try:
            collection = get_sentinel2_collection(
                start_date=params["start_date"],
                end_date=params["end_date"],
                geometry=geometry,
                max_cloud_cover=params["max_cloud"],
            )
            n_images = get_collection_size(collection)
        except Exception as exc:
            st.error(f"❌ Failed to load Sentinel-2 data: `{exc}`")
            return

    if n_images == 0:
        st.warning(
            f"**No cloud-free images found** between "
            f"`{params['start_date']}` and `{params['end_date']}` "
            f"with cloud cover < {params['max_cloud']}%.\n\n"
            "**Try:**\n"
            "- Extend the date range (use a wider window)\n"
            "- Increase the cloud cover slider in the sidebar"
        )
        return

    image_dates = get_image_dates(collection)
    st.success(
        f"✅ Found **{n_images} satellite image(s)** | "
        f"Dates: `{image_dates[0]}` → `{image_dates[-1]}`"
    )

    # ── Step 4: Compute NDVI ──────────────────────────────────────────────────
    with st.spinner("🧮 Computing NDVI (NIR − Red) / (NIR + Red)…"):
        try:
            ndvi_image = get_median_ndvi(collection, geometry)
            ndvi_stats = get_ndvi_stats(ndvi_image, geometry)
        except Exception as exc:
            st.error(f"❌ NDVI computation failed: `{exc}`")
            return

    mean_ndvi = ndvi_stats.get("NDVI_mean")

    # ── Step 5: Detect unhealthy zones ────────────────────────────────────────
    with st.spinner("🔍 Detecting unhealthy crop zones…"):
        try:
            unhealthy_mask = detect_unhealthy_zones(ndvi_image, geometry)
        except Exception as exc:
            st.warning(f"⚠️ Could not compute unhealthy zone mask: {exc}")
            unhealthy_mask = None

    # ── Step 6: Health percentages ────────────────────────────────────────────
    with st.spinner("📊 Calculating health breakdown…"):
        try:
            health_pct = compute_health_percentages(ndvi_image, geometry)
        except Exception as exc:
            st.warning(f"⚠️ Health % computation skipped: {exc}")
            health_pct = {"healthy": 0, "moderate": 0, "unhealthy": 0}

    # ── Step 7: Temporal NDVI series ─────────────────────────────────────────
    with st.spinner("📈 Building temporal NDVI series…"):
        try:
            temporal_df = get_temporal_ndvi(collection, geometry)
            trend_data  = get_ndvi_change(collection, geometry)
        except Exception as exc:
            st.warning(f"⚠️ Temporal analysis skipped: {exc}")
            temporal_df = pd.DataFrame()
            trend_data  = {}

    # ─────────────────────────────────────────────────────────────────────────
    # KPI SUMMARY ROW
    # ─────────────────────────────────────────────────────────────────────────

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="section-pill">📊 Key Metrics</div>', unsafe_allow_html=True)

    health_class = classify_ndvi(mean_ndvi)

    kpi1, kpi2, kpi3, kpi4 = st.columns(4)

    with kpi1:
        ndvi_display = f"{mean_ndvi:.3f}" if mean_ndvi is not None else "N/A"
        st.markdown(
            stat_card_html("Mean NDVI", ndvi_display,
                           health_class["emoji"] + " " + health_class["label"],
                           health_class["color"]),
            unsafe_allow_html=True,
        )
    with kpi2:
        st.markdown(
            stat_card_html("Healthy Area",
                           f"{health_pct['healthy']:.0f}%",
                           f"≥ 0.5 NDVI threshold", "#1a9850"),
            unsafe_allow_html=True,
        )
    with kpi3:
        st.markdown(
            stat_card_html("Unhealthy Area",
                           f"{health_pct['unhealthy']:.0f}%",
                           "< 0.3 NDVI threshold", "#d73027"),
            unsafe_allow_html=True,
        )
    with kpi4:
        trend = trend_data.get("trend", "—")
        change = trend_data.get("change")
        change_str = f"{change:+.3f} NDVI" if change is not None else "—"
        st.markdown(
            stat_card_html("Trend", trend, change_str, "#00d4aa"),
            unsafe_allow_html=True,
        )

    st.markdown("<br>", unsafe_allow_html=True)

    # ─────────────────────────────────────────────────────────────────────────
    # MAIN TABS
    # ─────────────────────────────────────────────────────────────────────────

    tab_map, tab_health, tab_temporal, tab_info = st.tabs([
        "🗺️  NDVI Map",
        "📊  Crop Health",
        "📈  Temporal Analysis",
        "ℹ️  Field Info",
    ])

    # ── Tab 1: Interactive NDVI Map ───────────────────────────────────────────
    with tab_map:
        st.markdown('<div class="section-pill">🗺️ Satellite NDVI Map</div>',
                    unsafe_allow_html=True)
        st.caption(
            "Colour scale: 🔴 Red (bare soil) → 🟡 Yellow (sparse) → 🟢 Green (healthy)  |  "
            "⚠️ Red overlay = NDVI < 0.3 (unhealthy zones)  |  Use scroll to zoom"
        )

        try:
            from streamlit_folium import st_folium
            ndvi_map = create_ndvi_map(ndvi_image, unhealthy_mask)
            st_folium(ndvi_map, width="100%", height=520, returned_objects=[])
        except ImportError:
            st.error(
                "Missing dependency: `streamlit-folium`\n\n"
                "Run: `pip install streamlit-folium`"
            )
        except Exception as exc:
            st.error(f"❌ Map rendering failed: `{exc}`")

    # ── Tab 2: Crop Health Analytics ──────────────────────────────────────────
    with tab_health:
        st.markdown('<div class="section-pill">📊 Crop Health Analysis</div>',
                    unsafe_allow_html=True)

        left_col, right_col = st.columns([1, 1])

        with left_col:
            # NDVI Gauge
            try:
                gauge_fig = create_ndvi_gauge(mean_ndvi)
                st.plotly_chart(gauge_fig, use_container_width=True)
            except Exception as exc:
                st.error(f"Gauge error: {exc}")

            # NDVI stats table
            st.markdown("#### 📋 NDVI Statistics")
            stats_data = {
                "Metric": ["Mean NDVI", "Min NDVI", "Max NDVI", "Std Deviation"],
                "Value":  [
                    f"{ndvi_stats.get('NDVI_mean', 0):.4f}" if ndvi_stats.get('NDVI_mean') is not None else "N/A",
                    f"{ndvi_stats.get('NDVI_min',  0):.4f}" if ndvi_stats.get('NDVI_min')  is not None else "N/A",
                    f"{ndvi_stats.get('NDVI_max',  0):.4f}" if ndvi_stats.get('NDVI_max')  is not None else "N/A",
                    f"{ndvi_stats.get('NDVI_stdDev', 0):.4f}" if ndvi_stats.get('NDVI_stdDev') is not None else "N/A",
                ],
                "Interpretation": [
                    health_class["emoji"] + " " + health_class["label"],
                    "Poorest area in field",
                    "Best area in field",
                    "Spatial variability",
                ],
            }
            st.dataframe(pd.DataFrame(stats_data), use_container_width=True, hide_index=True)

        with right_col:
            # Health donut chart
            try:
                donut_fig = create_health_donut(health_pct)
                st.plotly_chart(donut_fig, use_container_width=True)
            except Exception as exc:
                st.error(f"Donut chart error: {exc}")

            # Alerts
            st.markdown("#### 🚨 Health Alerts")
            if health_pct.get("unhealthy", 0) > 40:
                st.error(
                    f"🔴 **Critical:** {health_pct['unhealthy']:.0f}% of your field is unhealthy. "
                    "Investigate irrigation, soil nutrient deficiency, or pest damage."
                )
            elif health_pct.get("unhealthy", 0) > 20:
                st.warning(
                    f"🟡 **Moderate stress detected:** {health_pct['unhealthy']:.0f}% of the field "
                    "shows low NDVI. Monitor closely and consider intervention."
                )
            else:
                st.success(
                    f"🟢 **Field looks generally healthy!** Only "
                    f"{health_pct.get('unhealthy', 0):.0f}% of pixels are below the stress threshold."
                )

            if mean_ndvi is not None and mean_ndvi < NDVI_THRESHOLDS["moderate"]:
                st.error("⚠️ Mean NDVI is critically low — urgent agronomic action recommended.")
            elif mean_ndvi is not None and mean_ndvi < NDVI_THRESHOLDS["healthy"]:
                st.warning("🟡 Mean NDVI is in the moderate stress zone.")

    # ── Tab 3: Temporal NDVI Analysis ────────────────────────────────────────
    with tab_temporal:
        st.markdown('<div class="section-pill">📈 NDVI Over Time</div>',
                    unsafe_allow_html=True)

        # Line chart
        try:
            temporal_fig = create_temporal_chart(temporal_df)
            st.plotly_chart(temporal_fig, use_container_width=True)
        except Exception as exc:
            st.error(f"Temporal chart error: {exc}")

        # Data table
        if not temporal_df.empty:
            st.markdown("#### 📅 Per-Image Data")
            display_df = temporal_df.copy()
            display_df["date"] = display_df["date"].dt.strftime("%d %b %Y")
            display_df.columns = ["Date", "Mean NDVI", "Cloud Cover (%)"]
            display_df["Health"] = display_df["Mean NDVI"].apply(
                lambda v: classify_ndvi(v)["emoji"] + " " + classify_ndvi(v)["label"]
            )
            st.dataframe(display_df, use_container_width=True, hide_index=True)

            # Trend summary
            if trend_data.get("change") is not None:
                st.markdown("#### 🔍 Trend Summary")
                t1, t2, t3 = st.columns(3)
                t1.metric("First Image NDVI", f"{trend_data['first_ndvi']:.3f}")
                t2.metric("Latest Image NDVI", f"{trend_data['last_ndvi']:.3f}",
                          delta=f"{trend_data['change']:+.3f}")
                t3.metric("Overall Trend", trend_data["trend"])

    # ── Tab 4: Field Info ─────────────────────────────────────────────────────
    with tab_info:
        st.markdown('<div class="section-pill">ℹ️ Field Information</div>',
                    unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### 📍 Location Details")
            for k, v in FIELD_INFO.items():
                st.markdown(f"- **{k.replace('_', ' ').title()}:** {v}")

            st.markdown("#### 🛰️ Analysis Parameters")
            st.markdown(f"""
            - **Satellite:** Sentinel-2 Surface Reflectance (Harmonised)
            - **Date range:** `{params['start_date']}` → `{params['end_date']}`
            - **Cloud filter:** < {params['max_cloud']}%
            - **Images used:** {n_images}
            - **Pixel scale:** 10 m / pixel
            - **NDVI formula:** `(B8 − B4) / (B8 + B4)`
            """)

        with c2:
            st.markdown("#### 🗺️ Field Boundary Coordinates")
            from config import FIELD_COORDINATES
            coord_df = pd.DataFrame(
                FIELD_COORDINATES,
                columns=["Latitude", "Longitude"]
            )
            coord_df.index = coord_df.index + 1
            st.dataframe(coord_df, use_container_width=True)

            st.markdown("#### 🌿 NDVI Threshold Legend")
            st.markdown("""
            | Threshold | Category | Meaning |
            |-----------|----------|---------|
            | **NDVI ≥ 0.5** | 🟢 Healthy | Dense, active vegetation |
            | **0.3 – 0.5** | 🟡 Moderate | Sparse or stressed growth |
            | **< 0.3** | 🔴 Unhealthy | Bare soil, water, or dying crop |
            """)


# ─────────────────────────────────────────────────────────────────────────────
# MAIN ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def main():
    render_hero()

    params = render_sidebar()

    if params["run"]:
        st.markdown("---")
        render_results(params)
    else:
        render_welcome()

    # ── Footer ─────────────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown(
        "<p style='text-align:center;color:#555;font-size:12px'>"
        "🌾 Crop Monitoring System · Powered by Google Earth Engine + Sentinel-2 · "
        "Built with Streamlit"
        "</p>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
