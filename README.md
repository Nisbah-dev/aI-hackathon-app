# SiteWise

## Deploy on Streamlit Community Cloud

Select the GitHub repository and branch in Community Cloud. Set **Main file path** to `streamlit_app.py`. The root `requirements.txt` installs the Python dependencies. No Node.js build or separate API service is required for this entry point.

The bundled E-11 dataset contains illustrative environmental indicators. The app labels these values and supports importing client observations through **Data sources**. Map tiles require an internet connection.

### Optional deployment secrets

In the app's **Settings → Secrets**, add the following as needed using your own values.

```toml
SITEWISE_WORKSPACE_TOKEN = "replace-with-a-long-random-secret"
SITEWISE_ADMIN_TOKEN = "replace-with-a-different-random-secret"
# Required for storing authenticated feed credentials
# SITEWISE_CONNECTOR_KEY = "your-fernet-key"
# Optional Gemini integration
# GEMINI_API_KEY = "your-api-key"
# GEMINI_MODEL = "a-model-enabled-for-your-key"
```

Without a workspace token the app is public. Data changes require an admin token. Without a Gemini key, the copilot uses a local assessment template. Feed synchronization is manual in the Streamlit app.

Community Cloud's local filesystem is temporary. Uploaded observations and feed settings can be lost after a restart or redeploy. Use a durable database-backed storage implementation before relying on client updates in production. The shared-token access model is intended for a single-workspace pilot.

To run locally, install `requirements.txt` and run `streamlit run streamlit_app.py` from the repository root. The React and FastAPI deployment options below remain available.

A map-first planning workspace for screening urban heat and vegetation conditions and exploring budget allocations.

## Stack

- React, TypeScript and Vite for the browser workspace
- Folium and Leaflet for interactive maps, with Esri satellite and street basemaps
- FastAPI, Pydantic and SciPy for the API and allocation model
- PostgreSQL with PostGIS for spatial storage and versioned SQL migrations
- GeoPandas, Shapely and OSMnx for polygon preparation and OpenStreetMap boundary lookup
- Google Earth Engine for optional Sentinel-2 NDVI and Landsat surface temperature preparation
- Optional Gemini integration for a selected-block assessment

The original Colab exports have been removed. Product documents and the pitch deck remain in the repository.

## Quick start on Windows

Run `start.cmd` from the project folder, or double-click it. The launcher checks Python dependencies, builds the frontend when Node.js is available and starts the app at http://127.0.0.1:8000. Keep the window open while using SiteWise. Python 3 and Node.js 22 or later are required for the initial build.

## Start with Docker

Install Docker with Compose, then run

```sh
docker compose up --build
```

Open http://localhost:8000. The API documentation is at http://localhost:8000/docs. Compose initializes PostGIS and imports the bundled illustrative dataset. The included database password is for local development only.

## Local development

Use Python 3.12 and Node.js 22. From the repository root, create a virtual environment and install dependencies.

```sh
python -m venv .venv
# Activate first: .venv\Scripts\Activate.ps1 on Windows or source .venv/bin/activate on macOS/Linux
python -m pip install -r backend/requirements-dev.txt
```

Activate the virtual environment before installing packages. On Windows you can also use `.venv\Scripts\python.exe` directly in place of `python`. Start the API from the repository root.

```sh
python -m uvicorn backend.app.main:app --reload --port 8000
```

In another terminal, start the frontend.

```sh
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. Vite proxies API requests to port 8000. Without `DATABASE_URL`, the API reads the bundled GeoJSON file. Set `SITEWISE_DATA` to use another file. Environment variables must be exported in the shell or supplied by the deployment platform. The application does not automatically load .env files.

## Responsive workspace

The sidebar collapses on desktop and opens as a keyboard-accessible drawer on smaller screens. Scenario analytics, maps and forms adapt to the viewport.

## Workspace access

Set `SITEWISE_WORKSPACE_TOKEN` to a long, random secret before sharing a workspace containing client data. The app then requires sign-in for API and map access using an eight-hour HttpOnly, SameSite session cookie. Serve over HTTPS and configure your trusted reverse proxy to forward the HTTPS scheme so the cookie is marked Secure. Rotate the token to invalidate existing sessions.

The shared token is suitable for a single-workspace pilot. Add identity-based access, role permissions and tenant isolation for multi-client production use. Set `SITEWISE_ADMIN_TOKEN` separately to restrict source administration. The local default leaves the workspace open.

## Client data sources

Open **Settings → Data sources** to import a CSV or GeoJSON FeatureCollection, or connect a public HTTPS feed. Use existing block IDs and any of these fields: `ndvi`, `lst_c`, `water_constraint`, `environmental_pressure`, and `feasibility`. The Settings page includes a sample CSV. Imports update attributes of existing blocks and retain their geometry. Empty fields leave existing values unchanged.

For a feed, choose its response format and a manual or scheduled refresh interval. Select **Sync now** for an immediate update. Scheduled feeds run while the API process is online, and the workspace checks for updates every 30 seconds. Successful syncs recalculate scores and map layers. The latest accepted value wins when sources overlap. Disconnecting a feed removes its saved credential and stops future syncs, while retaining imported values and history.

For example, a CSV can contain `id,ndvi,lst_c,water_constraint` followed by a row such as `B01-02,0.42,34.5,45`. NDVI must be between -1 and 1, temperature is in °C, and screening scores use 0–100. Imports are limited to 2 MB and 10,000 rows. HTTPS feeds must use a public IPv4 address on port 443. Redirects, query parameters and private network endpoints are unsupported.

Source management is open in local development when `SITEWISE_ADMIN_TOKEN` is unset. **Before sharing the app**, configure a long random admin token and HTTPS through your deployment gateway. The Settings page prompts for that token. To enable optional bearer credentials for feeds, set `SITEWISE_CONNECTOR_KEY` to a Fernet key from your secret manager. Generate one locally with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Store the key securely and keep it stable across restarts. Feed tokens are encrypted at rest and never returned by the API.

Source state is stored in `SITEWISE_STATE_DIR`, defaulting to `.run/client-data`. Compose uses a persistent volume. For this MVP, run one API instance with a persistent writable volume. Multi-instance deployments need shared storage, coordinated scheduling and identity-based authorization.

## Scenario analytics

Open **Scenario analytics** and select Environmental profile, Water intelligence or Investment allocation. The profile compares the selected block with the area mean for the chosen map layer. Tree counts, canopy radius, additional interventions and rainfall produce a reproducible illustrative preview. Save up to three comparisons during the current app session or send the active scenario to the copilot.

For a quick walkthrough, select a block on the map, change the scenario inputs and save a comparison. Open Water intelligence to edit demand assumptions, then use Investment allocation to optimize a budget and view funded blocks. The copilot accepts a planning question and can review the active scenario.

See the [PRD coverage review](docs/PRD-coverage.md) for implemented requirements, limitations and roadmap work.

Water demand uses editable population, per-person demand and source shares that must total 100%. Conservation rates are placeholders in PKR. Groundwater levels, quality, aquifer properties and surface-water availability are unverified. Tree centers are placed on a deterministic grid inside the block. Canopy area is the union of clipped circles, using a local approximate projection. Existing canopy, road access, utilities and planting suitability are unknown. Rainwater estimates use fixed event coefficients and do not model site hydrology.

The PRD describes alternative road and development layout editing, verified water datasets and automated multi-scenario modelling as roadmap work. These are not implemented in this prototype. Saved comparisons are held in browser memory and reset on a full reload.

## Data and methodology

The bundled `data/demo.geojson` contains 18 conceptual blocks clipped to an OpenStreetMap geocoded E-11 boundary, covering approximately 325 hectares. All environmental indicators and scores are **synthetic interface fixtures**. They must not be presented as measured conditions in Islamabad. The boundary is not cadastral. Boundary data © OpenStreetMap contributors, available under the [ODbL](https://www.openstreetmap.org/copyright).

The Folium map and public Esri tile URLs work without an application API key. The layer control switches between Esri satellite, Esri street and OpenStreetMap street basemaps. Tile availability depends on the provider and internet access. Review Esri's usage terms and attribution requirements before public or commercial deployment. The Esri street service is a legacy basemap and may be retired. The React workspace embeds Folium directly. `streamlit-folium` is specific to Streamlit and is not required here.

For an OpenStreetMap-derived demonstration boundary, install the pipeline dependencies and run:

```sh
python -m pip install -r pipelines/requirements.txt
python pipelines/prepare_osm_blocks.py --place "E-11, Islamabad, Pakistan" --output data/osm_blocks.geojson
```

OSM geocoding is key-free and subject to Nominatim usage limits. The returned boundary is not an official cadastral boundary. The command clips conceptual blocks to that boundary and leaves indicators empty until observations are supplied. Set `SITEWISE_DATA` to the output to view the blocks without scores. For an existing local boundary, use `--boundary path/to/boundary.geojson`.

To prepare observations, supply a GeoJSON file of valid planning polygons with a unique `id` property. Install pipeline dependencies and authenticate an Earth Engine-enabled Google Cloud project.

```sh
python -m pip install -r pipelines/requirements.txt
earthengine authenticate
python pipelines/prepare_earth_engine.py blocks.geojson data/observed.geojson --project YOUR_PROJECT --start 2025-06-01 --end 2025-09-01 --name "E-11, Islamabad"
```

The pipeline masks clouds and computes block means from median composites. It records the observation period and source in the output. Landsat surface temperature is a land-surface measurement, distinct from air temperature. Cloud cover and sensor resolution can leave missing observations. Optional input polygon properties `water_constraint`, `environmental_pressure` and `feasibility` are scores from 0–100. Verify their provenance before use. Missing inputs remain unavailable on the map and prevent a complete priority ranking.

For file mode, point `SITEWISE_DATA` at the output. For PostGIS, set `DATABASE_URL` and import it.

```sh
python -m backend.app.migrate
python -m backend.app.ingest data/observed.geojson
```

Import replaces the selected study area transactionally. Set `STUDY_AREA_ID` for the API and use `--area-id` on import to select another area. Restart API instances after importing because the active dataset is cached in memory.

The map offers heat exposure, green-cover gap, water constraint, environmental pressure, implementation feasibility, environmental need and investment priority. Heat is scaled from 25–45 °C to 0–100 and clipped. Green gap is `(1 - NDVI) × 100`, clipped to 0–100. Need combines 30% heat, 30% green gap, 20% water and 20% pressure. Priority combines 75% need and 25% feasibility. These are screening weights and thresholds, requiring local calibration. Gray indicates unavailable data.

The optimizer uses a binary mixed-integer model with a budget constraint and at most one intervention package per block. Unit costs, density and benefit multipliers in `backend/app/analysis.py` are illustrative assumptions. Outputs require site surveys, feasibility checks and local cost estimates. The model does not predict temperature reduction or runoff.

## Gemini

Set `GEMINI_API_KEY` on the server to enable generated assessments. `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`, listed in the [Google model catalogue](https://ai.google.dev/gemini-api/docs/models). The API validates a structured intervention suggestion, which users can open in the investment lab. Without a key, the UI provides a clearly labeled template assessment. A configured key sends the selected block's indicators, dataset metadata, question and any included scenario assumptions to Google. Confirm your organization's data-sharing policy and test generation with your key.

## Validation

```sh
python -m pytest backend/tests
ruff check backend pipelines
cd frontend
npm run lint
npm test
npm run build
```

GitHub Actions runs backend tests, frontend tests, the production build and a Docker image build.

## Production deployment

The Docker image serves the built frontend and API on `PORT`, defaulting to 8000. Deploy it to Cloud Run or another managed container service. Use a managed PostgreSQL instance with PostGIS enabled and run migrations and ingestion as a controlled deployment job.

Before public launch, configure managed identity and authorization at the gateway, TLS, shared rate limits and request quotas, a secret manager, database backups and monitoring. The built-in copilot limit is per process and does not provide a global quota. Restrict database access to the service identity. Review Esri basemap terms and attribution for your traffic.

The API is intended for a single active study area per instance. For larger deployments, serve spatial tiles and add pagination, persistent scenario storage, audit logs and shared cache invalidation. Test with representative data and browser accessibility tools before a municipal rollout.
