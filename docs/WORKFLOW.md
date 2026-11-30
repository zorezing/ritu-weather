# ritu-weather workflow

How data flows through the system, from raw global-model output
to verified, delivered forecasts. (Diagram version:
`outputs/presentation/05_ritu_workflow.png`, regenerate with
`python src/flowchart.py`.)

```mermaid
flowchart TD
    A["GLOBAL MODELS<br/>GFS + ECMWF past forecasts<br/>Open-Meteo Previous Runs · +24h/+48h"]
    B["GROUND TRUTH<br/>IMD weather · CPCB PM2.5<br/>ERA5 / CAMS interim stand-ins"]
    C["LOCAL CONTEXT<br/>7 NCR points · hour · season · elevation"]
    D["LOCAL BIAS CORRECTION (MOS)<br/>LightGBM residual models<br/>Train Jan–Sep 2024 · validate Oct–Nov<br/>2 laptops, git-synced job queue"]
    E["CORRECTED FORECASTS<br/>Temperature · dewpoint · wind · rain<br/>Per point, +24h/+48h"]
    F["DECISION PRODUCTS<br/>Fog risk · heat stress<br/>PM2.5 / AQI per area"]
    G["LEARNING CURVE<br/>Accuracy vs training-data size<br/>Recorded every run"]
    H["VERIFY — PUBLISHED SCORECARD<br/>December test vs IMD/CPCB<br/>Raw vs corrected, always shown"]
    I["DELIVER — WHERE PEOPLE ARE<br/>WhatsApp alerts · phone widgets · dashboard<br/>Plain words, per area"]

    A --> D
    B --> D
    C --> D
    D --> E
    D --> F
    D --> G
    E --> H
    F --> H
    F --> I
    G --> H
```

## Reading it top to bottom

1. **Inputs** — what the global models predicted, what actually
   happened (IMD/CPCB), and local context for the 7 NCR points.
2. **Correction** — MOS models learn each global model's
   Delhi-specific error (residual = truth − raw forecast).
3. **Products** — corrected forecasts plus the decision layer
   (fog, heat, per-area AQI) and the learning-curve record.
4. **Verify & deliver** — everything is graded on unseen
   December data against IMD/CPCB and published; delivery goes
   to WhatsApp/widgets in plain words.

Compared with systems like SAFAR/IITM-EWS (full chemical
transport modelling with data assimilation and nested grids,
built for government GRAP decisions), ritu-weather deliberately
takes the lightweight path: reuse global-model output, correct
it locally, verify openly, and deliver to households.
