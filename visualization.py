"""
visualization.py — Charts and maps for the Crop Monitoring Dashboard
Uses pure folium + GEE tile URLs for the map (avoids geemap.foliumap
which has a known incompatibility with python-box >= 7).
Uses Plotly for analytics charts.
"""

import ee
import folium
import plotly.graph_objects as go
import pandas as pd

from config import (
    FIELD_CENTER, FIELD_COORDINATES,
    NDVI_VIS_PARAMS, UNHEALTHY_VIS_PARAMS,
    NDVI_PALETTE, NDVI_THRESHOLDS,
    MAP_ZOOM, MAP_HEIGHT_PX,
    FIELD_BORDER_COLOR, FIELD_BORDER_WIDTH,
)


def _get_gee_tile_layer(
    image: ee.Image,
    vis_params: dict,
    name: str,
    opacity: float = 1.0,
) -> folium.TileLayer:
    """
    Convert a GEE ee.Image into a folium TileLayer.

    Uses the official EE Maps API (getMapId) to get a tile URL,
    then wraps it in a standard folium TileLayer.

    Args:
        image:      ee.Image to render.
        vis_params: Visualisation parameters (min, max, palette).
        name:       Layer name shown in LayerControl.
        opacity:    Tile opacity (0-1).

    Returns:
        folium.TileLayer ready to add to a folium.Map.
    """
    map_id_dict = image.getMapId(vis_params)
    tile_url    = map_id_dict["tile_fetcher"].url_format

    return folium.TileLayer(
        tiles=tile_url,
        attr="Google Earth Engine | Sentinel-2",
        name=name,
        overlay=True,
        control=True,
        opacity=opacity,
    )

# ─── shared Plotly dark-theme defaults ────────────────────────────────────────
_DARK_BG   = "#0d1117"
_CARD_BG   = "#161b22"
_TEXT      = "#e6edf3"
_GRID      = "#21262d"
_FONT_FAM  = "Inter, Segoe UI, sans-serif"



# -----------------------------------------------------------------------------
# NDVI MAP
# -----------------------------------------------------------------------------

def create_ndvi_map(
    ndvi_image: ee.Image,
    unhealthy_mask: ee.Image | None = None,
) -> folium.Map:
    """
    Build an interactive folium.Map with:
      • Google satellite basemap (no API key needed via Esri)
      • NDVI colour layer via GEE tile URL  (red → yellow → green)
      • Unhealthy zones overlay             (semi-transparent red)
      • Gold field boundary polygon
      • Field centre marker

    Uses pure folium — no geemap dependency, avoiding the
    python-box incompatibility in geemap.foliumap.

    Args:
        ndvi_image:     Median NDVI ee.Image clipped to the field.
        unhealthy_mask: Optional binary ee.Image (1 = unhealthy).

    Returns:
        folium.Map — pass to streamlit_folium.st_folium().
    """
    # ── base map ─────────────────────────────────────────────────────────────
    m = folium.Map(
        location=FIELD_CENTER,
        zoom_start=MAP_ZOOM,
        tiles=None,           # we add tiles manually below
    )

    # Satellite basemap (Esri World Imagery — free, no API key)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery",
        name="🛰️ Satellite",
        overlay=False,
        control=True,
    ).add_to(m)

    # ── GEE NDVI layer ────────────────────────────────────────────────────────
    try:
        ndvi_layer = _get_gee_tile_layer(
            ndvi_image, NDVI_VIS_PARAMS, "🌿 NDVI", opacity=0.85
        )
        ndvi_layer.add_to(m)
    except Exception as exc:
        # GEE not authenticated yet — map still renders without NDVI
        print(f"[NDVI layer] {exc}")

    # ── Unhealthy zones overlay ───────────────────────────────────────────────
    if unhealthy_mask is not None:
        try:
            unhealthy_layer = _get_gee_tile_layer(
                unhealthy_mask, UNHEALTHY_VIS_PARAMS,
                "⚠️ Unhealthy Zones", opacity=0.65,
            )
            unhealthy_layer.add_to(m)
        except Exception as exc:
            print(f"[Unhealthy layer] {exc}")

    # ── Field boundary polygon ────────────────────────────────────────────────
    folium_coords = [[lat, lon] for lat, lon in FIELD_COORDINATES]
    folium.Polygon(
        locations=folium_coords,
        color=FIELD_BORDER_COLOR,
        weight=FIELD_BORDER_WIDTH,
        fill=True,
        fill_color=FIELD_BORDER_COLOR,
        fill_opacity=0.05,
        tooltip=folium.Tooltip(
            "<b>Chak 7-11/L, Lahorianwala</b><br>"
            "District Sahiwal, Punjab, Pakistan<br>"
            "<i>~1.6 ha / 4 acres</i>",
            sticky=True,
        ),
    ).add_to(m)

    # ── Field centre marker ───────────────────────────────────────────────────
    folium.Marker(
        location=FIELD_CENTER,
        popup=folium.Popup("Your Field Centre<br>30.5459°N, 72.8134°E", max_width=200),
        tooltip="📍 Field Centre",
        icon=folium.Icon(color="green", icon="leaf", prefix="fa"),
    ).add_to(m)

    # ── Simple colour-bar (HTML legend) ───────────────────────────────────────
    legend_html = """
    <div style="position:fixed;bottom:20px;left:20px;z-index:1000;
                background:rgba(13,17,23,0.88);border:1px solid #30363d;
                border-radius:10px;padding:10px 14px;font-family:Inter,sans-serif;
                font-size:11px;color:#e6edf3;">
      <b style="font-size:12px">NDVI Scale</b><br>
      <div style="display:flex;align-items:center;gap:6px;margin-top:6px">
        <div style="width:120px;height:12px;border-radius:4px;
          background:linear-gradient(to right,
            #d73027,#f46d43,#fdae61,#fee08b,#d9ef8b,#a6d96a,#1a9850);">
        </div>
      </div>
      <div style="display:flex;justify-content:space-between;width:120px;margin-top:2px">
        <span>−0.2</span><span>0.8</span>
      </div>
      <div style="margin-top:6px">🔴 Bare soil &nbsp; 🟡 Sparse &nbsp; 🟢 Healthy</div>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    # ── Layer control ─────────────────────────────────────────────────────────
    folium.LayerControl(collapsed=False).add_to(m)

    return m
# MEAN NDVI GAUGE
# ─────────────────────────────────────────────────────────────────────────────

def create_ndvi_gauge(mean_ndvi: float | None) -> go.Figure:
    """
    Plotly gauge showing the field-average NDVI score.

    Colour-coded zones:
      Red    [−0.2, 0.3]  — unhealthy
      Amber  [0.3,  0.5]  — moderate stress
      Green  [0.5,  1.0]  — healthy

    Args:
        mean_ndvi: Mean NDVI value over the field (None = no data).

    Returns:
        Plotly Figure.
    """
    value = round(mean_ndvi, 3) if mean_ndvi is not None else 0.0

    if mean_ndvi is None:
        bar_color = "#808080"
    elif mean_ndvi >= NDVI_THRESHOLDS["healthy"]:
        bar_color = "#1a9850"
    elif mean_ndvi >= NDVI_THRESHOLDS["moderate"]:
        bar_color = "#fdae61"
    else:
        bar_color = "#d73027"

    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=value,
        delta={
            "reference": NDVI_THRESHOLDS["healthy"],
            "decreasing": {"color": "#d73027"},
            "increasing": {"color": "#1a9850"},
            "suffix": " vs healthy",
        },
        number={"font": {"size": 48, "color": bar_color, "family": _FONT_FAM}},
        gauge={
            "axis": {
                "range": [-0.2, 1.0],
                "tickwidth": 1,
                "tickcolor": "#555",
                "tickfont": {"color": _TEXT},
            },
            "bar": {"color": bar_color, "thickness": 0.25},
            "bgcolor": _CARD_BG,
            "borderwidth": 1,
            "bordercolor": "#30363d",
            "steps": [
                {"range": [-0.2, 0.3], "color": "#2d1515"},
                {"range": [0.3,  0.5], "color": "#2a2000"},
                {"range": [0.5,  1.0], "color": "#152d15"},
            ],
            "threshold": {
                "line": {"color": "white", "width": 3},
                "thickness": 0.75,
                "value": NDVI_THRESHOLDS["healthy"],
            },
        },
        title={
            "text": "Mean NDVI Score",
            "font": {"size": 15, "color": _TEXT, "family": _FONT_FAM},
        },
    ))

    fig.update_layout(
        paper_bgcolor=_CARD_BG,
        font={"color": _TEXT, "family": _FONT_FAM},
        margin={"t": 50, "b": 10, "l": 20, "r": 20},
        height=280,
    )
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# HEALTH DONUT CHART
# ─────────────────────────────────────────────────────────────────────────────

def create_health_donut(health_pct: dict) -> go.Figure:
    """
    Donut chart showing % of field in each crop health category.

    Args:
        health_pct: Dict with keys "healthy", "moderate", "unhealthy".

    Returns:
        Plotly Figure.
    """
    labels = ["🟢 Healthy (≥0.5)", "🟡 Moderate (0.3–0.5)", "🔴 Unhealthy (<0.3)"]
    values = [
        health_pct.get("healthy",   0),
        health_pct.get("moderate",  0),
        health_pct.get("unhealthy", 0),
    ]
    colors = ["#1a9850", "#f4a933", "#d73027"]

    dominant_idx = values.index(max(values))
    dominant_pct = values[dominant_idx]
    dominant_lbl = ["Healthy", "Moderate", "Unhealthy"][dominant_idx]

    fig = go.Figure(go.Pie(
        labels=labels,
        values=values,
        hole=0.58,
        marker={"colors": colors, "line": {"color": _DARK_BG, "width": 2}},
        textinfo="label+percent",
        textfont={"size": 12, "color": "white"},
        hovertemplate="<b>%{label}</b><br>%{value:.1f}% of field<extra></extra>",
        sort=False,
    ))

    fig.add_annotation(
        text=f"<b>{dominant_pct:.0f}%</b><br>{dominant_lbl}",
        x=0.5, y=0.5,
        font={"size": 15, "color": _TEXT, "family": _FONT_FAM},
        showarrow=False,
    )

    fig.update_layout(
        title={"text": "🌾 Field Health Breakdown", "font": {"size": 16, "color": _TEXT, "family": _FONT_FAM}},
        paper_bgcolor=_CARD_BG,
        font={"color": _TEXT, "family": _FONT_FAM},
        legend={"bgcolor": _CARD_BG, "bordercolor": "#30363d", "borderwidth": 1,
                "orientation": "h", "y": -0.15, "x": 0.5, "xanchor": "center"},
        margin={"t": 55, "b": 60, "l": 10, "r": 10},
        height=360,
    )
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# TEMPORAL LINE CHART
# ─────────────────────────────────────────────────────────────────────────────

def create_temporal_chart(temporal_df: pd.DataFrame) -> go.Figure:
    """
    Line chart of mean NDVI over time, with threshold bands.

    Shows:
      - Green shaded band  → healthy zone (> 0.5)
      - Amber shaded band  → moderate stress (0.3–0.5)
      - Red shaded band    → unhealthy zone (< 0.3)
      - Cyan line + markers for each satellite acquisition

    Args:
        temporal_df: DataFrame with columns: date (datetime), mean_ndvi.

    Returns:
        Plotly Figure.  Returns a placeholder if no data.
    """
    fig = go.Figure()

    # ── threshold background bands ────────────────────────────────────────────
    fig.add_hrect(y0=0.5, y1=1.0,  fillcolor="#1a9850", opacity=0.07,
                  annotation_text="Healthy zone",
                  annotation_position="top right",
                  annotation_font_color="#1a9850")
    fig.add_hrect(y0=0.3, y1=0.5,  fillcolor="#f4a933", opacity=0.08,
                  annotation_text="Moderate stress",
                  annotation_position="top right",
                  annotation_font_color="#f4a933")
    fig.add_hrect(y0=-0.2, y1=0.3, fillcolor="#d73027", opacity=0.07,
                  annotation_text="Unhealthy",
                  annotation_position="top right",
                  annotation_font_color="#d73027")

    if temporal_df.empty:
        fig.add_annotation(
            text="📭  No satellite data found for this period.<br>Try extending the date range or raising the cloud-cover limit.",
            x=0.5, y=0.5, xref="paper", yref="paper",
            showarrow=False,
            font={"size": 14, "color": "#888"},
            align="center",
        )
    else:
        # Colour each marker by its NDVI value
        marker_colors = [
            "#1a9850" if v >= 0.5 else ("#f4a933" if v >= 0.3 else "#d73027")
            for v in temporal_df["mean_ndvi"]
        ]

        fig.add_trace(go.Scatter(
            x=temporal_df["date"],
            y=temporal_df["mean_ndvi"],
            mode="lines+markers",
            name="Mean NDVI",
            line={"color": "#00d4aa", "width": 2.5, "shape": "spline"},
            marker={
                "size": 11,
                "color": marker_colors,
                "line": {"width": 2, "color": "white"},
            },
            hovertemplate=(
                "<b>%{x|%d %b %Y}</b><br>"
                "Mean NDVI: <b>%{y:.3f}</b><extra></extra>"
            ),
        ))

        # ── threshold reference lines ─────────────────────────────────────────
        fig.add_hline(
            y=NDVI_THRESHOLDS["healthy"],
            line={"dash": "dash", "color": "#1a9850", "width": 1.5},
            annotation_text="Healthy threshold 0.5",
            annotation_font_color="#1a9850",
        )
        fig.add_hline(
            y=NDVI_THRESHOLDS["moderate"],
            line={"dash": "dash", "color": "#d73027", "width": 1.5},
            annotation_text="Stress threshold 0.3",
            annotation_font_color="#d73027",
        )

    fig.update_layout(
        title={
            "text": "📈 NDVI Over Time — Chak 7-11/L, Sahiwal",
            "font": {"size": 17, "color": _TEXT, "family": _FONT_FAM},
        },
        xaxis_title="Acquisition Date",
        yaxis_title="Mean NDVI",
        yaxis_range=[-0.25, 1.05],
        plot_bgcolor=_DARK_BG,
        paper_bgcolor=_CARD_BG,
        font={"color": _TEXT, "family": _FONT_FAM},
        xaxis={"gridcolor": _GRID, "showgrid": True, "zeroline": False},
        yaxis={"gridcolor": _GRID, "showgrid": True, "zeroline": False},
        hovermode="x unified",
        legend={"bgcolor": _CARD_BG, "bordercolor": "#30363d", "borderwidth": 1},
        margin={"t": 60, "b": 50, "l": 60, "r": 40},
        height=420,
    )
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# STAT CARDS  (helper for app.py)
# ─────────────────────────────────────────────────────────────────────────────

def stat_card_html(title: str, value: str, subtitle: str, color: str) -> str:
    """
    Return raw HTML for a single dark-styled metric card.
    Render in Streamlit with st.markdown(…, unsafe_allow_html=True).
    """
    return f"""
    <div style="
        background: linear-gradient(135deg, #161b22 0%, #1c2333 100%);
        border: 1px solid #30363d;
        border-left: 4px solid {color};
        border-radius: 10px;
        padding: 18px 20px;
        text-align: center;
        box-shadow: 0 4px 15px rgba(0,0,0,0.4);
    ">
      <p style="margin:0;font-size:12px;color:#8b949e;font-family:{_FONT_FAM};
                letter-spacing:1px;text-transform:uppercase">{title}</p>
      <p style="margin:6px 0 4px;font-size:28px;font-weight:700;color:{color};
                font-family:{_FONT_FAM}">{value}</p>
      <p style="margin:0;font-size:12px;color:#8b949e;font-family:{_FONT_FAM}">{subtitle}</p>
    </div>
    """
