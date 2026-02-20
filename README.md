# ⚡ SheetPulse — Real-Time Weather Analytics Dashboard

> A production-ready full-stack weather analytics platform built with **FastAPI**, **Open-Meteo API**, **Matplotlib**, and **Google Sheets** — designed for continuous weather monitoring, anomaly detection, and automated reporting.

---

## 📌 What is SheetPulse?

SheetPulse is an **end-to-end data pipeline and dashboard application** that:

1. **Fetches** live weather data (temperature, humidity, precipitation, wind speed) for multiple Indian cities from the [Open-Meteo API](https://open-meteo.com/) — completely free, no API key required.
2. **Stores** raw JSON responses and normalized records in a relational database (SQLite or PostgreSQL).
3. **Cleans & transforms** the data — handles missing values, validates schemas, and normalizes hourly time-series.
4. **Computes analytics** — mean, median, standard deviation, rolling averages, min/max per metric, and per-city aggregations.
5. **Detects anomalies** — uses z-score statistical method to flag unusual weather readings automatically.
6. **Generates charts** — creates beautiful dark-themed PNG charts using Matplotlib (temperature, precipitation, wind, humidity, and anomaly visualizations per city).
7. **Displays a dashboard** — a premium dark-themed web UI with 6 pages: Home, Live Data, Trends, Analytics, Sheets Sync, and Admin.
8. **Syncs to Google Sheets** — pushes ingestion logs, latest snapshots, hourly aggregates, and anomalies to a Google Sheet via a real service account integration.

All of this runs **continuously on a scheduler** (default: every 15 minutes) and can also be triggered manually from the UI.

---

## 🎯 Why SheetPulse?

| Problem | SheetPulse Solution |
|---|---|
| Weather data is scattered across APIs | Centralized ingestion → storage → analytics pipeline |
| Manual data exports to spreadsheets | Automated Google Sheets sync with structured tabs |
| Hard to spot weather anomalies | Z-score anomaly detection running on every cycle |
| No visual dashboards without paid tools | Built-in Matplotlib chart generation + web dashboard |
| Complex setup with API keys | Open-Meteo = zero API keys, runs immediately |

---

## 🏗️ Architecture

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│  Open-Meteo  │────▸│   Ingestion  │────▸│   SQLite /   │
│  Weather API │     │  (httpx +    │     │  PostgreSQL  │
│  (no key)    │     │   retries)   │     │              │
└──────────────┘     └──────────────┘     └──────┬───────┘
                                                 │
                     ┌───────────────────────────┘
                     ▼
              ┌──────────────┐     ┌──────────────┐
              │   Clean &    │────▸│  Analytics   │
              │  Transform   │     │  (stats,     │
              │              │     │  z-score,    │
              │              │     │  rolling)    │
              └──────────────┘     └──────┬───────┘
                                          │
                    ┌─────────────────────┘
                    ▼                     ▼
             ┌──────────────┐     ┌──────────────┐
             │  Matplotlib  │     │ Google Sheets │
             │  PNG Charts  │     │   Sync        │
             └──────┬───────┘     └──────────────┘
                    │
                    ▼
             ┌──────────────┐
             │   FastAPI    │
             │  Dashboard   │
             │  (Jinja2 +   │
             │   HTMX)      │
             └──────────────┘
```

### Pipeline Flow (runs every 15 min)

1. **Ingest** — Fetch hourly weather JSON from Open-Meteo for each enabled city
2. **Clean** — Validate response schema, handle nulls, drop invalid timestamps
3. **Transform** — Normalize raw JSON into `WeatherPoint` records, deduplicate by (location, timestamp)
4. **Store** — Persist raw JSON + normalized points in the database
5. **Analytics** — Compute aggregates (mean/median/std/sum) and detect anomalies (z-score ≥ 2.0)
6. **Charts** — Generate 5 PNG charts per city (temperature, precipitation, wind, humidity, anomalies) with rolling averages overlay
7. **Sync** — Push IngestionLog, LatestSnapshot, HourlyAggregates, and Anomalies to Google Sheets

---

## 🖥️ Dashboard Pages

| Page | URL | Description |
|---|---|---|
| **Home** | `/` | System status: enabled locations, total data points, anomaly count, scheduler status, sync status |
| **Live Data** | `/live` | Cards showing the latest weather reading per city (temp, humidity, precipitation, wind) |
| **Trends** | `/trends` | Matplotlib PNG chart gallery with 24h/7d time-window toggle per city |
| **Analytics** | `/analytics` | Aggregate statistics table + anomaly list with severity badges (LOW/MEDIUM/HIGH) |
| **Sheets Sync** | `/sheets` | Sync status, Sync Now button, enable instructions, sync history table |
| **Admin** | `/admin` | Location config, scheduler controls, manual pipeline trigger buttons |

---

## 📊 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health check + scheduler/sheets status |
| `GET` | `/api/latest?location_id=` | Latest weather reading per city |
| `GET` | `/api/timeseries?location_id=&metric=&from=&to=` | Historical time-series data |
| `POST` | `/api/run-ingestion` | Trigger full pipeline (ingest → analytics → charts → sync) |
| `POST` | `/api/run-analytics` | Run analytics on existing data |
| `POST` | `/api/run-charts` | Regenerate all PNG charts |
| `POST` | `/api/run-sync` | Sync data to Google Sheets |
| `GET` | `/api/config` | View current config |
| `POST` | `/api/config` | Update config (only in local mode) |

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- pip

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/fastapi-sheetpulse.git
cd fastapi-sheetpulse
```

### 2. Create Virtual Environment

```bash
python -m venv .venv
source .venv/bin/activate    # macOS/Linux
# .venv\Scripts\activate     # Windows
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
cp .env.example .env
# Edit .env if you want to change defaults
```

### 5. Run the Server

```bash
uvicorn app.main:app --reload
```

### 6. Open the Dashboard

Navigate to **http://127.0.0.1:8000** in your browser.

> ✅ On startup, SheetPulse will automatically:
> - Create the database and seed 6 default cities
> - Start the scheduler (fetches every 15 min)
> - Trigger an initial pipeline run
> - Generate charts once data is available

---

## 🔧 Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./sheetpulse.db` | Database connection (supports PostgreSQL via `postgresql://...`) |
| `GOOGLE_SHEET_ID` | *(empty)* | Your Google Sheet ID (from URL) |
| `GOOGLE_SHEETS_SA_JSON_PATH` | `credentials/service_account.json` | Path to service account JSON key |
| `REFRESH_MINUTES` | `15` | Pipeline execution interval |

---

## 📊 Google Sheets Integration

SheetPulse uses a **real Google Sheets integration** via a service account. If credentials are missing, the app runs perfectly without it — sync features are simply disabled with a clear banner.

### Setup Steps

1. Go to [Google Cloud Console](https://console.cloud.google.com) → Create/select a project
2. **Enable** the Google Sheets API
3. Go to **IAM & Admin → Service Accounts** → Create a new service account
4. Click the service account → **Keys** tab → **Add Key → JSON** → Download
5. Place the downloaded JSON at `credentials/service_account.json`
6. Create a Google Sheet with these tabs (exact names):

   | Tab Name | Purpose |
   |---|---|
   | `Config` | Source-of-truth for city configuration |
   | `IngestionLog` | Append-only log of each fetch cycle |
   | `LatestSnapshot` | Most recent reading per city |
   | `HourlyAggregates` | Statistical summaries |
   | `Anomalies` | Detected outliers |

7. **Share the sheet** with the service account email (found in the JSON file under `client_email`) — give **Editor** access
8. Copy the Sheet ID from the URL (`https://docs.google.com/spreadsheets/d/<SHEET_ID>/edit`) and set it in `.env`
9. Restart the app — headers are auto-created if missing

### Credential Security

- `credentials/` is in `.gitignore` — never committed
- Rotate keys periodically in Google Cloud Console
- In production, use Google Secret Manager or environment-injected secrets

---

## 🗄️ Database Schema

SheetPulse uses **SQLAlchemy ORM** with 6 tables:

| Table | Purpose | Key Columns |
|---|---|---|
| `locations` | City configuration | name, lat, lon, timezone, enabled |
| `raw_weather` | Raw API responses | location_id, fetched_at, raw_json |
| `weather_points` | Normalized hourly data | location_id, timestamp, temperature, humidity, precipitation, windspeed |
| `aggregates` | Statistical summaries | location_id, window_start/end, mean/median/std_temp, mean_wind, total_precip, mean_humidity |
| `anomalies` | Outlier detections | location_id, timestamp, metric, value, z_score |
| `sync_logs` | Sheets sync audit trail | ran_at, status, rows_written, error_message |

Default: **SQLite** (`sheetpulse.db`). Override with `DATABASE_URL=postgresql://...` for production.

---

## 📈 Charts (Matplotlib PNG)

All charts are **server-generated PNGs** using Matplotlib — no client-side JavaScript charting. Charts are saved under `app/static/charts/` with deterministic filenames and regenerated on each analytics run.

**Per-city charts:**
- `{city}_temperature_{window}.png` — Temperature time-series with rolling average
- `{city}_precipitation_{window}.png` — Precipitation bars
- `{city}_windspeed_{window}.png` — Wind speed with anomaly markers
- `{city}_humidity_{window}.png` — Humidity trend
- `{city}_anomalies_{window}.png` — All metrics overlaid with anomaly scatter points

Windows: `24h` (last 24 hours) and `168h` (last 7 days).

**Styling:** Dark background theme with color-coded metrics (🔴 temp, 🟢 wind, 🔵 precipitation, 🟡 anomalies, 🟣 rolling average).

---

## 🔬 Analytics Engine

### Aggregates
For each city over a 24-hour window:
- **Mean, Median, Std Dev** for temperature
- **Mean** wind speed and humidity
- **Total** precipitation

### Anomaly Detection
Uses the **z-score method**:
- For each metric (temp, humidity, precipitation, wind), compute mean and std dev over the data window
- Flag any reading where `|z-score| ≥ 2.0` (configurable threshold)
- Classify severity: `|z| > 3` = HIGH, `|z| > 2.5` = MEDIUM, else LOW

### Rolling Averages
- 6-hour rolling window applied to each metric
- Overlaid on trend charts as dashed purple line
- NaN-aware (skips missing values in window)

---

## 📁 Project Structure

```
fastapi-sheetpulse/
├── app/
│   ├── main.py                    # FastAPI app factory + lifespan events
│   ├── core/
│   │   ├── settings.py            # Pydantic settings (env loading)
│   │   └── logging.py             # Structured logging
│   ├── db/
│   │   ├── models.py              # 6 SQLAlchemy ORM models
│   │   └── session.py             # Engine factory + DB init + city seeding
│   ├── ingest/
│   │   └── open_meteo_client.py   # httpx client + tenacity retries
│   ├── clean/
│   │   └── validators.py          # Schema validation + missing value handling
│   ├── transform/
│   │   └── feature_engineering.py # Raw JSON → normalized WeatherPoint records
│   ├── analytics/
│   │   ├── stats.py               # Mean/median/std/min/max aggregation
│   │   ├── rolling.py             # Rolling average computation
│   │   └── anomalies.py           # Z-score anomaly detection
│   ├── charts/
│   │   └── generator.py           # Matplotlib PNG chart generation
│   ├── sheets/
│   │   ├── client.py              # Google Sheets auth + CRUD helpers
│   │   ├── config_reader.py       # Read Config tab as source-of-truth
│   │   └── sync_writer.py         # Write to IngestionLog/Snapshot/Aggregates/Anomalies
│   ├── scheduler/
│   │   └── jobs.py                # APScheduler with job locks + manual triggers
│   ├── routes/
│   │   ├── pages.py               # 6 Jinja2 page routes
│   │   └── api.py                 # REST API endpoints
│   ├── templates/                 # Jinja2 HTML templates (7 files)
│   └── static/
│       ├── css/style.css           # Premium dark dashboard CSS
│       └── charts/                 # Generated PNG charts
├── tests/
│   ├── test_analytics.py          # 9 unit tests (stats, anomalies, rolling)
│   └── test_charts.py             # 3 unit tests (PNG file generation)
├── credentials/                   # Service account JSON (gitignored)
├── default_config.yaml            # Default 6 Indian cities
├── requirements.txt
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
└── README.md
```

---

## 🧪 Running Tests

```bash
source .venv/bin/activate
python -m pytest tests/ -v
```

Expected output: **12 tests passing** (9 analytics + 3 chart generation).

---

## 🐳 Docker Deployment

```bash
# Build and run
docker-compose up --build

# Access at http://localhost:8000
```

The Docker setup mounts your `credentials/` directory as read-only and persists generated charts in a Docker volume.

---

## 🌦️ Default Cities (India)

| City | Latitude | Longitude | Timezone |
|---|---|---|---|
| Delhi | 28.6139 | 77.2090 | Asia/Kolkata |
| Mumbai | 19.0760 | 72.8777 | Asia/Kolkata |
| Bengaluru | 12.9716 | 77.5946 | Asia/Kolkata |
| Hyderabad | 17.3850 | 78.4867 | Asia/Kolkata |
| Chennai | 13.0827 | 80.2707 | Asia/Kolkata |
| Kolkata | 22.5726 | 88.3639 | Asia/Kolkata |

Cities can be managed via the Admin page (local mode) or via the Google Sheet Config tab (sheet-controlled mode).

---

## 🛠️ Tech Stack

| Component | Technology |
|---|---|
| Backend | FastAPI (Python 3.10+) |
| Database | SQLAlchemy + SQLite / PostgreSQL |
| Weather API | Open-Meteo (free, no key) |
| Charts | Matplotlib (server-side PNG) |
| UI | Jinja2 templates + HTMX |
| Scheduler | APScheduler |
| Google Sheets | google-api-python-client + Service Account |
| HTTP Client | httpx + tenacity (retries) |
| Analytics | NumPy + SciPy |

---

## 🔧 Troubleshooting

| Issue | Solution |
|---|---|
| "Sheets sync disabled" banner | Place valid `credentials/service_account.json` and set `GOOGLE_SHEET_ID` in `.env` |
| "No data" on dashboard pages | Click **Run Pipeline** button or wait for the scheduler |
| Google Sheets permission error | Share the Google Sheet with the service account email address |
| Charts not appearing on Trends page | Ensure pipeline has run at least once (check Home page for data point count) |
| Import errors after cloning | Run `pip install -r requirements.txt` inside your virtual environment |
| Port already in use | Use `uvicorn app.main:app --reload --port 8001` to pick a different port |

---

## 📜 License

MIT License — free to use, modify, and distribute.

---

<p align="center">
  Built with ❤️ using FastAPI, Open-Meteo, Matplotlib & Google Sheets
</p>
]]>
