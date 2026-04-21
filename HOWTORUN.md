# 🌾 Crop Monitoring System
**Sentinel-2 NDVI Analysis Dashboard**
**Field: Chak 7-11/L, Lahorianwala — District Sahiwal, Punjab, Pakistan**

---

## 🧩 About This Project — What Problem Does It Solve?

### The Problem

Smallholder farmers in rural Punjab, Pakistan — and across South Asia — face a persistent and costly challenge:
**they cannot see the full picture of their crop health without physically walking every inch of their field.**

This creates several real-world problems:

- 🌿 **Stress goes unnoticed** — irrigation failures, nutrient deficiencies, and pest damage in remote corners of a field are often spotted too late, reducing yield.
- 🌧️ **Poor decision-making** — without data, decisions about when to irrigate, fertilise, or apply pesticides are based on guesswork rather than evidence.
- 💸 **Wasted resources** — blanket application of water and chemicals across an entire field wastes money when only specific zones actually need attention.
- 📉 **Yield losses** — early signs of crop stress, if detected within days, can be corrected; but if detected weeks later (after a manual inspection), it is too late.

Traditional solutions — hiring agronomists for field surveys or buying expensive aerial drone services — are unaffordable for most small farmers.

---

### The Solution

This project is a **free, automated, satellite-based Crop Monitoring System** built specifically for a ~1.6-hectare agricultural field in Chak 7-11/L, Lahorianwala, District Sahiwal.

It solves the above problems by:

| Solution | How |
|----------|-----|
| 🛰️ **Remote field inspection** | Uses free Sentinel-2 satellite imagery (10 m resolution, revisit every ~5 days) — no drone or field visit needed |
| 📊 **Quantified crop health** | Computes NDVI (Normalized Difference Vegetation Index) — a scientifically validated measure of plant health — for every pixel of the field |
| 🗺️ **Spatial health map** | Generates a colour-coded interactive map showing exactly *which zones* of the field are healthy, stressed, or failing |
| 📈 **Trend tracking** | Analyses NDVI changes over time to detect whether crop health is improving or declining season-over-season |
| 🚨 **Automatic alerts** | Triggers warnings when unhealthy area exceeds critical thresholds — no data science knowledge required |
| 💻 **Zero-cost toolchain** | Built entirely on free tools: Google Earth Engine (free for non-commercial use), Python, and Streamlit |

---

### Who Is This For?

- **Farmers & landowners** who want data-driven insight into their field without expensive surveys
- **Agricultural researchers & students** studying remote sensing or precision agriculture in Pakistan
- **Agronomists & extension workers** who support multiple fields and need rapid, scalable crop health overviews
- **Developers** learning to build GEE-powered agricultural dashboards

---

### Key Impact

> By replacing costly manual inspections with free satellite analysis, this system gives any farmer with an internet connection the same crop-health visibility that was previously only available to large agribusinesses.

---

## 📋 What This System Does

This dashboard connects to **Google Earth Engine**, downloads real **Sentinel-2 satellite imagery**
of your field, computes the **NDVI (vegetation health index)**, and displays:

- An **interactive NDVI map** with colour-coded health zones
- A **donut chart** showing % of field that is healthy / stressed / unhealthy
- A **temporal trend chart** showing NDVI changes over the selected period
- **Automatic alerts** when unhealthy zones are detected

---

## 🖥️ System Requirements

| Requirement | Minimum |
|------------|---------|
| OS | Windows 10/11 |
| Python | 3.9 or higher |
| Google Account | Required (free) |
| GEE Registration | Required (free) |
| Internet | Required |

---

## 🚀 How to Run (Step-by-Step)

### STEP 1 — Register for Google Earth Engine (one-time)

1. Go to **https://earthengine.google.com/signup/**
2. Sign in with your Google account
3. Fill the registration form (usually approved instantly)
4. You'll also need to create a **GEE Cloud Project**:
   - Visit https://code.earthengine.google.com/
   - Click on the project dropdown (top-right)
   - Note your **Project ID** — you'll enter it in the app

---

### STEP 2 — Open Terminal in the Project Folder

```
Press  Win + R  →  type  cmd  →  press Enter

Then navigate to the project:
    cd f:\fields\crop_monitor
```

---

### STEP 3 — Run the Setup Script (one-time only)

Double-click **`setup.bat`** OR run in terminal:

```bash
setup.bat
```

This will:
1. ✅ Create a Python virtual environment
2. ✅ Install all required libraries
3. ✅ Open a browser for Google Earth Engine authentication

**When the browser opens:** sign in with your Google account and click "Allow".

---

### STEP 4 — Launch the Dashboard

After setup, double-click **`run_app.bat`** OR:

```bash
# Activate the virtual environment
venv\Scripts\activate

# Start the dashboard
streamlit run app.py
```

Your browser will automatically open at:  **http://localhost:8501**

---

### STEP 5 — Use the Dashboard

1. Enter your **GEE Project ID** in the sidebar (left panel)
2. Adjust the **date range** if needed
3. Set the **cloud cover threshold** (default 20%)
4. Click **🚀 Run Analysis**
5. Wait ~30–60 seconds for satellite data to load

---

## 📁 Project Structure

```
crop_monitor/
├── app.py              ← Main Streamlit dashboard (run this)
├── config.py           ← Field coordinates, thresholds, colours
├── gee_utils.py        ← Google Earth Engine data loading
├── ndvi_analysis.py    ← NDVI computation & health analysis
├── visualization.py    ← Maps and charts
├── requirements.txt    ← Python dependencies
├── setup.bat           ← One-time setup script (Windows)
├── run_app.bat         ← Launch dashboard (Windows)
└── HOWTORUN.md         ← This file
```

---

## ⚠️ Troubleshooting

### "GEE Initialisation failed"
```bash
# Re-authenticate:
earthengine authenticate
```

### "No satellite images found"
- Increase the date range (try 3 months)
- Raise the cloud cover slider to 40–50%
- Punjab can have hazy/cloudy periods in winter — try summer months

### "pip not found"
- Reinstall Python from python.org and check "Add to PATH"

### "streamlit is not recognized"
```bash
# Make sure venv is activated:
venv\Scripts\activate
streamlit run app.py
```

### App loads but map is blank
- Check your internet connection
- Make sure GEE authentication succeeded
- Try a different browser

---

## 🔬 Technical Details

| Detail | Value |
|--------|-------|
| **Satellite** | Sentinel-2 Level-2A (Surface Reflectance) |
| **GEE Collection** | `COPERNICUS/S2_SR_HARMONIZED` |
| **Red band** | B4 — 665 nm |
| **NIR band** | B8 — 842 nm |
| **Resolution** | 10 metres per pixel |
| **Cloud masking** | QA60 band (bits 10 & 11) |
| **NDVI formula** | `(B8 − B4) / (B8 + B4)` |
| **Healthy threshold** | NDVI ≥ 0.5 |
| **Stress threshold** | NDVI ≥ 0.3 |

---

## 📞 Field Details

| Parameter | Value |
|-----------|-------|
| Location | Chak 7-11/L, Lahorianwala |
| District | Sahiwal, Punjab, Pakistan |
| Area | ~1.6 hectares (~4 acres) |
| Coordinates | 30.5452°N – 30.5467°N, 72.8127°E – 72.8141°E |

---

*Built with ❤️ using Google Earth Engine, Sentinel-2, and Streamlit*
