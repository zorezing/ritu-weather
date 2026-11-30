# Technical Project Documentation: Lightweight Regional AI Weather Forecasting System (India Edition)

## 1. Executive Summary & Project Scope

### 1.1 Objective
Build, train, evaluate, and deploy a lightweight machine learning model ($< 2\text{ million}$ parameters) capable of generating **24-hour local weather forecasts** (2m temperature, relative humidity/dewpoint, 10m wind, and precipitation probability) alongside automated **forecast error charts** for a target city in India using $100\%$ free, open-access meteorological and geospatial datasets.

### 1.2 Core Methodology
Single-point historical weather models fail beyond a few hours because weather is driven by fluid advection—tomorrow's weather at a target city is largely today's weather moving in from upwind. To overcome this blind spot without simulating the entire planet, this system uses an **Upwind Halo** architecture:
*   **Dynamic Input:** A $500\text{ km} \times 500\text{ km}$ regional atmospheric grid centered on the target city, capturing both surface weather and upper-air steering winds ($500\text{ hPa}$ and $850\text{ hPa}$).
*   **Static Input:** High-resolution terrain and land-cover maps ($10\text{ m}$ to $250\text{ m}$) aggregated onto the working grid to capture local elevation, coastlines, urban heat islands, and soil properties.
*   **Live Operational Bridge:** Solves the $\approx 5\text{-day}$ publication lag of ERA5 reanalysis by fine-tuning and running live inference on free, global operational feeds covering India—specifically **NOAA GFS 0-hour analysis** (AWS Open Data) and **Open-Meteo APIs**.

### 1.3 Target Resource Footprint
*   **Parameter Count:** $500\text{K}$ to $2\text{M}$ parameters ($< 15\text{ MB}$ in FP32; $< 5\text{ MB}$ quantized to INT8).
*   **Training Time:** Under $1\text{ hour}$ on a single consumer GPU (e.g., RTX 3060/4060 or a free Google Colab T4) using 10 years of hourly regional data.
*   **Inference Latency:** $< 30\text{ ms}$ on a standard CPU or edge device (e.g., Raspberry Pi / Jetson Nano).

---

## 2. Upfront Design Constraints & Reality Checks

Before implementation begins, the engineering plan accounts for four foundational realities:
1.  **Standalone vs. Hybrid MOS Trade-off:** A standalone Upwind Halo model is effective for $6\text{-to-}24\text{-hour}$ local forecasting. If maximum accuracy at $24\text{-to-}72\text{ hours}$ is the top priority, switching the model to **Hybrid Model Output Statistics (MOS)**—feeding NOAA GFS's raw 24h forecast into the fusion head so the small AI acts as a local bias corrector—will consistently outperform a purely standalone regional box.
2.  **The ERA5 Live Gap:** ERA5 is the gold standard for historical training but lags behind real time by roughly 5 days. Live inference *must* use operational feeds (NOAA GFS 0h analysis or Open-Meteo), requiring a dedicated fine-tuning step to prevent calibration drift.
3.  **Data Engineering Effort:** Expect roughly $80\%$ of project effort to go into downloading, regridding, aligning coordinate reference systems (CRS), and enforcing strict chronological splits to avoid temporal data leakage.
4.  **Validation Order:** Validate the end-to-end pipeline on **2m Temperature** first (smooth, continuous field) before introducing chaotic variables like **Precipitation**.

---

## 3. Free Data Architecture & Inventory (India Coverage)

All data sources listed below provide full coverage of India at zero cost.

| Data Layer | Source | Resolution & Coverage | Access Method & License | Purpose in Pipeline |
| :--- | :--- | :--- | :--- | :--- |
| **1. Historical Training Grid** | **ERA5 Reanalysis** (Copernicus CDS) | $0.25^\circ$ ($\approx 31\text{ km}$), hourly, 1940–present (Global / India) | Free via `cdsapi` Python client (CC-BY) | Primary 10-year historical training dataset (surface + upper-air steering levels) |
| **2. Live Operational Feed (Commercial-Safe)** | **NOAA GFS 0-Hour Analysis** (AWS Open Data) | $0.25^\circ$ ($\approx 28\text{ km}$), updates every 6 hours ($00, 06, 12, 18\text{ UTC}$) (Global / India) | **$100\%$ Free** (commercial use allowed), no AWS account needed via `s3://noaa-gfs-bdp-pds/` | Live real-time inference input and domain-adaptation fine-tuning |
| **3. Live & Archived Benchmarks** | **Open-Meteo API** (Forecast, Previous Runs, Single Runs) | $9\text{--}25\text{ km}$ global models (ECMWF, GFS, ICON) covering India | **Free for non-commercial use** (no API key, up to $10,000\text{ calls/day}$, CC BY 4.0) | Rapid prototyping, live JSON feeds, and archived forecast runs for RMSE error charts |
| **4. Static Elevation (DEM)** | **Copernicus DEM (GLO-30)** / **NASA SRTM** | $30\text{ m}$ global | Free GeoTIFF via OpenTopography / AWS Open Data | Extracts local altitude, slope, aspect, and sub-grid terrain roughness |
| **5. Static Land Cover** | **ESA WorldCover** | $10\text{ m}$ global | Free GeoTIFF via ESA Portal / AWS Open Data | Maps urban heat islands, forests, cropland, and coastlines |
| **6. Static Soil & Macro Indices** | **ISRIC SoilGrids** & **NOAA PSL / BOM** | $250\text{ m}$ soil; daily scalar climate indices | Free WCS / GeoTIFF & CSV feeds | Soil thermal inertia + **MJO, ENSO, and IOD** indices for Indian Monsoon regimes |

### 3.1 Core Meteorological & Geospatial Variables
*   **Surface Atmospheric State:** 2m Temperature ($T_{2m}$), 2m Dewpoint ($T_{d2m}$), 10m Wind Components ($U_{10}, V_{10}$), Mean Sea Level Pressure ($\text{MSLP}$), Pressure Tendency ($\frac{dP}{dt}$ over last 6h), Total Precipitation, Downward Shortwave Solar Radiation.
*   **Upper-Air Steering Currents:** $500\text{ hPa}$ Geopotential Height ($Z_{500}$), $850\text{ hPa}$ Temperature ($T_{850}$), and $850\text{ hPa}$ Wind Vectors ($U_{850}, V_{850}$).
*   **Static Terrain Features:** Mean Elevation, Sub-Grid Elevation Standard Deviation (roughness), Slope, Aspect, Fractional Urban Cover ($\%$), Fractional Water Cover ($\%$), Soil Sand/Clay Fractions.
*   **Temporal & Macro Scalars:** Cyclical time encodings ($\sin/\cos$ of Hour-of-Day and Day-of-Year) plus daily MJO, ENSO, and IOD indices.

---

## 4. System & Model Architecture

### 4.1 Dual-Branch Spatio-Temporal Network
To fuse coarse time-series atmospheric grids with fine static geography without wasting compute, the model uses a compact dual-branch architecture:

1.  **Dynamic Atmospheric Branch (`Conv2D + GRU` or `ConvLSTM`):**
    *   *Input Tensor:* $(B, T, C_{\text{dyn}}, H, W)$, where $T \in [6, 12]$ past hourly steps, $C_{\text{dyn}} \approx 12\text{--}15$ atmospheric channels, and $H \times W$ is the spatial grid (e.g., $24 \times 24$ or $32 \times 32$).
    *   *Function:* Captures incoming weather fronts, wind advection, and pressure gradients moving across the $500\text{ km}$ halo toward the center target pixel.
2.  **Static Terrain Branch (Shallow `2D CNN`):**
    *   *Input Tensor:* $(B, C_{\text{stat}}, H, W)$ containing aggregated DEM roughness, slope, aspect, urban $\%$, and water $\%$.
    *   *Function:* Extracts a fixed spatial representation of local microclimate boundaries (hills, coastlines, cities).
3.  **Fusion & Direct-Horizon Prediction Head (`MLP`):**
    *   Concatenates the dynamic latent vector, static terrain embedding, and temporal/climate scalars.
    *   Outputs **direct predictions** at $+6\text{h}$, $+12\text{h}$, and $+24\text{h}$ for the center target city (avoiding recursive 1-hour rollout loops).
    *   *Optional Hybrid MOS Input:* Concatenate the raw NOAA GFS $+24\text{h}$ forecast for the target city directly into this head to enable bias-corrected forecasting.

### 4.2 Loss Functions
To prevent blurry forecasts and handle skewed precipitation distributions:
*   **Continuous Fields (Temperature, Wind, Pressure):** Huber Loss or L1 Loss ($\mathcal{L}_1$).
*   **Precipitation:** Dual-head output combining **Binary Cross-Entropy (BCE)** for rain occurrence (e.g., rain $> 0.5\text{ mm}$) with **weighted L1 loss** for rain intensity when rain occurs:
    $$\mathcal{L}_{\text{total}} = \lambda_{\text{cont}} \mathcal{L}_{\text{Huber}}(\hat{y}_{\text{cont}}, y_{\text{cont}}) + \lambda_{\text{prob}} \mathcal{L}_{\text{BCE}}(\hat{p}_{\text{rain}}, \mathbb{I}_{y_{\text{rain}} > 0.5}) + \lambda_{\text{int}} \mathcal{L}_{\text{wL1}}(\hat{y}_{\text{rain}}, y_{\text{rain}})$$

---

## 5. Step-by-Step Implementation Roadmap

### Phase 1: Domain Scoping & Grid Definition
1.  Select the target Indian city coordinates $(\text{lat}, \text{lon})$.
2.  Define the Upwind Halo bounding box extending $\pm 2.5^\circ$ to $\pm 4.0^\circ$ ($\approx 300\text{--}450\text{ km}$) in all directions.
3.  Standardize a target working grid (e.g., $24 \times 24$ for fast prototyping, or a $2\text{ km}$ regional grid if performing high-res terrain downscaling).

### Phase 2: Data Ingestion
1.  **Historical ERA5:** Pull 10 years of hourly surface and pressure-level NetCDF files cropped to the bounding box via `cdsapi`. Submit requests in 1-year chunks to avoid Copernicus server queue timeouts.
2.  **Static Terrain (One-Time):** Download Copernicus GLO-30 ($30\text{ m}$) and ESA WorldCover ($10\text{ m}$) GeoTIFF tiles covering the bounding box.
3.  **Baseline Archive:** Fetch $1\text{--}2\text{ years}$ of archived forecast runs (GFS / ECMWF IFS) for the target city via Open-Meteo's **Previous Runs** API to populate benchmark error charts.

### Phase 3: Preprocessing & Tensor Alignment
1.  **Regridding:** Use `xarray` and `rioxarray` to bilinearly interpolate ERA5 onto the working grid and aggregate $10\text{ m}\text{--}30\text{ m}$ static rasters into each cell.
2.  **Terrain Feature Engineering:** Compute mean elevation, sub-grid standard deviation ($\sigma_{\text{elev}}$), slope, aspect, $\%$ urban, and $\%$ water per working grid cell.
3.  **Leakage-Free Standardization:** Normalize each channel via $x_{\text{norm}} = \frac{x - \mu_{\text{train}}}{\sigma_{\text{train}}}$, computing $\mu_{\text{train}}$ and $\sigma_{\text{train}}$ strictly on the training split.
4.  **Chronological Split (Never Shuffle Randomly):**
    *   **Train:** Years 1–8 (e.g., 2016–2023)
    *   **Validation:** Year 9 (2024)
    *   **Test:** Year 10 (2025–2026)

### Phase 4: Training & Hyperparameter Tuning
1.  Validate the full pipeline on **2m Temperature** first.
2.  Train with `AdamW`, cosine annealing learning rate schedule, dropout ($0.1\text{--}0.2$), and early stopping on validation loss.
3.  Apply weighted random sampling in the PyTorch `DataLoader` to oversample top-$5\%$ extreme weather days (heatwaves, heavy monsoon cloudbursts, cyclones).

### Phase 5: Evaluation & Error Charts
1.  Evaluate on the held-out Test year using **RMSE**, **MAE**, and **Mean Bias Error (MBE)** across lead times ($+1\text{h}$ to $+24\text{h}$):
    $$\text{RMSE} = \sqrt{\frac{1}{N}\sum_{i=1}^{N}(\hat{y}_i - y_i)^2}, \qquad \text{Bias} = \frac{1}{N}\sum_{i=1}^{N}(\hat{y}_i - y_i)$$
2.  Plot comparative lead-time error charts against two mandatory baselines:
    *   **Persistence Baseline:** Tomorrow's forecast equals today's observation ($\hat{y}_{t+24} = y_t$).
    *   **Operational Global Baseline:** Raw NOAA GFS / ECMWF IFS archived runs from Open-Meteo.
3.  Break down error charts across Indian meteorological seasons: **Winter (Jan–Feb)**, **Pre-Monsoon/Summer (Mar–May)**, **Southwest Monsoon (Jun–Sep)**, and **Post-Monsoon (Oct–Dec)**.

### Phase 6: Live Operational Deployment
1.  **Domain Adaptation (Fine-Tuning):** Fine-tune the ERA5-trained weights for a few epochs on archived **NOAA GFS 0-hour analysis** (`pgrb2.0p25.f000` files from `s3://noaa-gfs-bdp-pds/`) or Open-Meteo's Historical Forecast 0h analysis so the model adapts to live operational biases.
2.  **Automated Inference Pipeline:**
    *   Schedule a cron job every 6 hours aligned with NOAA GFS cycles ($00, 06, 12, 18\text{ UTC}$).
    *   Download the latest cropped 0-hour analysis using unsigned `boto3` (`Config(signature_version=UNSIGNED)`) or Open-Meteo JSON.
    *   Run the quantized model, store the $+24\text{h}$ forecast, and automatically append realized error metrics to the dashboard 24 hours later.

---

## 6. Risk Matrix & Engineering Mitigations

| Risk / Bottleneck | Root Cause | Mitigation Strategy |
| :--- | :--- | :--- |
| **1. Lateral Boundary Decay** | Unknown air masses outside the $500\text{ km}$ box create edge artifacts during recursive multi-step rollouts. | Predict **directly to $+6\text{h}/+12\text{h}/+24\text{h}$** (no recursive 1-hour loops) and maintain a wide $500\text{--}800\text{ km}$ halo box. |
| **2. "Double Penalty" Rain Blur** | Standard MSE punishes slightly shifted storms twice, forcing the AI to predict blurry drizzle everywhere. | Predict **precipitation probability** (BCE) alongside weighted L1 intensity instead of pure MSE. |
| **3. Sub-Grid Terrain Blindness** | Coarse $28\text{--}31\text{ km}$ atmospheric pixels flatten hills, valleys, and coastlines that trigger local convection. | Fuse $30\text{ m}$ Copernicus DEM (roughness, slope, aspect) and $10\text{ m}$ ESA WorldCover ($\%$ urban/water) into the static CNN branch. |
| **4. ERA5-to-Live Domain Shift** | ERA5 has a $\approx 5\text{-day}$ lag and cannot run live; live feeds carry slightly different calibration biases. | Fine-tune on **NOAA GFS 0-hour analysis** (AWS S3) or Open-Meteo 0h analysis; apply random input channel dropout during training for sensor resilience. |
| **5. Weak Extreme Event Peaks** | Rare 1-in-20-year cyclones or cloudbursts are underrepresented in a 10-year window. | Oversample extreme anomaly days in the `DataLoader` and feed scalar **MJO / ENSO / IOD** indices for macro-regime context. |

---

## 7. Recommended Tech Stack & Hardware

*   **Data Ingestion & Geospatial:** Python 3.11+, `cdsapi`, `boto3` (unsigned S3 access for NOAA GFS), `requests` (Open-Meteo), `xarray`, `cfgrib`, `rioxarray`, `rasterio`, `netCDF4`
*   **Machine Learning:** PyTorch (Dual-Branch CNN + GRU), LightGBM (optional fast tabular / Hybrid MOS baseline), `scikit-learn`
*   **Visualization & Dashboards:** `matplotlib`, `plotly`
*   **Minimum Hardware:** $16\text{ GB}$ RAM, $\approx 50\text{ GB}$ free SSD storage (for 10 years of cropped regional NetCDF data), and $1$ consumer GPU (RTX 3060+ or free Google Colab T4).