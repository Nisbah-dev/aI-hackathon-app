"""Streamlit Community Cloud entry point for SiteWise."""

import hashlib
import hmac
import os
from uuid import uuid4

import folium
import streamlit as st
from fastapi import HTTPException
from shapely.geometry import Point, shape
from streamlit_folium import st_folium

from backend.app import sources
from backend.app.analysis import INTERVENTIONS, allocate
from backend.app.main import CopilotRequest, ScenarioPreview, copilot, dataset
from backend.app.scenarios import ADDITIONAL, WATER_OPTIONS, preview

st.set_page_config(page_title="SiteWise", page_icon="🌿", layout="wide")

SECRET_KEYS = (
    "GEMINI_API_KEY", "GEMINI_MODEL", "SITEWISE_WORKSPACE_TOKEN",
    "SITEWISE_ADMIN_TOKEN", "SITEWISE_CONNECTOR_KEY", "DATABASE_URL",
    "STUDY_AREA_ID", "SITEWISE_DATA", "SITEWISE_STATE_DIR",
)
try:
    for key in SECRET_KEYS:
        if key in st.secrets and key not in os.environ:
            os.environ[key] = str(st.secrets[key])
except FileNotFoundError:
    pass

LAYERS = {
    "Investment priority": "priority",
    "Environmental need": "environmental_need",
    "Heat exposure": "heat_score",
    "Green-cover gap": "green_gap",
    "Water constraint": "water_constraint",
    "Environmental pressure": "environmental_pressure",
    "Implementation feasibility": "feasibility",
}


def authorized(env_key, session_key):
    secret = os.getenv(env_key, "")
    if not secret:
        return False
    fingerprint = hashlib.sha256(secret.encode()).hexdigest()
    if st.session_state.get(session_key) == fingerprint:
        return True
    with st.form(session_key + "_form"):
        token = st.text_input("Access token", type="password")
        submitted = st.form_submit_button("Sign in")
    if submitted:
        if hmac.compare_digest(token.encode(), secret.encode()):
            st.session_state[session_key] = fingerprint
            st.rerun()
        st.error("Incorrect access token.")
    return False


def score_color(value, feasibility=False):
    if value is None:
        return "#a3aab0"
    if feasibility:
        return "#74a68b" if value >= 70 else "#e8b85d" if value >= 55 else "#df8250" if value >= 40 else "#b94d37"
    return "#b94d37" if value >= 70 else "#df8250" if value >= 55 else "#e8b85d" if value >= 40 else "#74a68b"


def show_map(blocks, field, selected, trees=None, radius=3):
    bounds = [shape(b["geometry"]).bounds for b in blocks]
    west, south = min(b[0] for b in bounds), min(b[1] for b in bounds)
    east, north = max(b[2] for b in bounds), max(b[3] for b in bounds)
    m = folium.Map(location=[(south + north) / 2, (west + east) / 2], tiles="OpenStreetMap")
    folium.TileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery", name="Satellite imagery",
    ).add_to(m)
    features = []
    for b in blocks:
        value = b[field]
        features.append({
            "type": "Feature", "geometry": b["geometry"],
            "properties": {"id": b["id"], "score": "Unavailable" if value is None else f"{value:.1f}/100",
                           "fill": score_color(value, field == "feasibility")},
        })
    folium.GeoJson(
        {"type": "FeatureCollection", "features": features},
        style_function=lambda f: {
            "fillColor": f["properties"]["fill"], "fillOpacity": 0.72,
            "color": "#173d32" if f["properties"]["id"] == selected else "#ffffff",
            "weight": 4 if f["properties"]["id"] == selected else 1.5,
        },
        tooltip=folium.GeoJsonTooltip(fields=["id", "score"], aliases=["Block", "Score"]),
    ).add_to(m)
    for lat, lon in trees or []:
        folium.Circle([lat, lon], radius=radius, color="#174d31", fill=True, fill_opacity=0.7).add_to(m)
    m.fit_bounds([[south, west], [north, east]])
    folium.LayerControl().add_to(m)
    result = st_folium(m, height=480, use_container_width=True, key="planning_map",
                       returned_objects=["last_clicked"])
    click = result.get("last_clicked") if result else None
    if click and click != st.session_state.get("last_map_click"):
        st.session_state["last_map_click"] = click
        point = Point(click["lng"], click["lat"])
        for b in blocks:
            if shape(b["geometry"]).covers(point) and b["id"] != selected:
                st.session_state["pending_block"] = b["id"]
                st.rerun()


def show_sources(blocks):
    st.header("Data sources")
    if not os.getenv("SITEWISE_ADMIN_TOKEN"):
        st.info("An administrator must configure SITEWISE_ADMIN_TOKEN to enable data changes.")
        return
    if not authorized("SITEWISE_ADMIN_TOKEN", "source_admin"):
        return
    st.caption("Changes apply to the shared study area. Imports override matching fields.")
    ids = {b["id"] for b in blocks}
    st.write("Supported fields", ", ".join(sources.FIELDS))
    st.download_button("Download sample CSV", f"id,ndvi,lst_c,water_constraint,environmental_pressure,feasibility\n{blocks[0]['id']},0.4,35,55,60,70\n",
                       file_name="sample.csv", mime="text/csv")
    with st.form("import_file"):
        name = st.text_input("Source name")
        upload = st.file_uploader("CSV or GeoJSON", type=["csv", "geojson"])
        submit = st.form_submit_button("Import data")
    if submit and upload:
        try:
            records = sources.parse_records(upload.getvalue().decode("utf-8-sig"), upload.name.rsplit(".", 1)[-1].lower(), ids)
            sources.save_records(str(uuid4()), records, name.strip()[:100] or "File import", "file")
            dataset.cache_clear()
            st.success("Data imported.")
            st.rerun()
        except (ValueError, UnicodeError) as exc:
            st.error(str(exc))
    with st.form("connect_feed"):
        feed_name = st.text_input("Feed name")
        url = st.text_input("Public HTTPS feed URL")
        fmt = st.selectbox("Feed format", ["geojson", "csv"])
        token = st.text_input("Bearer token (optional)", type="password")
        connect = st.form_submit_button("Connect feed")
    if connect:
        try:
            sources.connect(feed_name.strip()[:100] or "HTTPS feed", url, token or None, fmt)
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
    info = sources.list_sources()
    for source in info["sources"]:
        st.write(source["name"], "·", source["updated_at"] or "Not synced")
        if source["error"]:
            st.warning(source["error"])
        if source["url"]:
            left, right = st.columns(2)
            if left.button("Sync now", key="sync_" + source["id"]):
                try:
                    sources.sync(source["id"], ids)
                    dataset.cache_clear()
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
            if right.button("Disconnect", key="disconnect_" + source["id"]):
                sources.disconnect(source["id"])
                st.rerun()
    st.caption("Feed synchronization is manual in this deployment.")
    if info["history"]:
        st.subheader("Recent imports")
        st.dataframe(info["history"])


if os.getenv("SITEWISE_WORKSPACE_TOKEN") and not authorized("SITEWISE_WORKSPACE_TOKEN", "workspace"):
    st.stop()

try:
    data = dataset()
except Exception:
    st.error("The study area could not be loaded. Check the deployment data configuration.")
    st.stop()

blocks = data["blocks"]
by_id = {b["id"]: b for b in blocks}
if "pending_block" in st.session_state:
    st.session_state["selected_block"] = st.session_state.pop("pending_block")

st.sidebar.title("SiteWise")
st.sidebar.caption(data["name"])
page = st.sidebar.radio("Workspace", ["Map & profile", "Scenario analytics", "Investment allocation", "AI copilot", "Data sources", "Municipal report"])
selected = st.sidebar.selectbox("Planning block", list(by_id), key="selected_block")
block = by_id[selected]
st.title("SiteWise | Urban planning workspace")
st.caption(data["metadata"].get("status", "Source status unspecified"))
st.info(data["metadata"].get("note", "Verify source provenance before using these results."))

if page == "Map & profile":
    layer = st.selectbox("Map layer", list(LAYERS))
    show_map(blocks, LAYERS[layer], selected)
    st.subheader(selected + " environmental profile")
    cols = st.columns(3)
    for col, label, value in zip(cols, ["Priority", "NDVI", "Surface temperature"],
                                 [block["priority"], block["ndvi"], block["lst_c"]]):
        col.metric(label, "Unavailable" if value is None else f"{value:.1f}" if label != "NDVI" else f"{value:.2f}")
    st.dataframe([{ "Indicator": label, "Score": block[field]} for label, field in LAYERS.items()])
    with st.expander("Data provenance"):
        st.json(data["metadata"])
        st.json(block["field_sources"])

elif page == "Scenario analytics":
    st.header("Scenario analytics")
    st.caption("Illustrative estimates. Confirm site suitability and assumptions locally.")
    with st.form("scenario"):
        trees = st.number_input("Proposed trees", 0, 500, 50)
        radius = st.number_input("Canopy radius (m)", 0.5, 20.0, 3.0)
        intervention = st.selectbox("Water or shade intervention", ADDITIONAL)
        area = st.number_input("Intervention area (m²)", 0.0, 1_000_000.0, 0.0)
        rain = st.number_input("Rainfall event (mm)", 0.0, 1000.0, 25.0)
        population = st.number_input("Assumed population", 0, 10_000_000, 500)
        demand = st.number_input("Litres per person per day", 0.0, 1000.0, 120.0)
        municipal = st.slider("Municipal share (%)", 0, 100, 50)
        groundwater = st.slider("Groundwater share (%)", 0, 100, 35)
        run = st.form_submit_button("Run scenario")
    if run:
        try:
            settings = ScenarioPreview(block_id=selected, tree_count=trees, canopy_radius_m=radius,
                                       intervention=intervention, intervention_area_m2=area, rainfall_mm=rain,
                                       population=population, litres_per_person_day=demand,
                                       source_shares={"Municipal": municipal, "Groundwater": groundwater,
                                                      "Tanker": 100 - municipal - groundwater})
            result = preview(block, settings)
            st.session_state["preview_result"] = (selected, radius, result)
        except ValueError as exc:
            st.error(str(exc))
    saved = st.session_state.get("preview_result")
    if saved and saved[0] == selected:
        result = saved[2]
        scenario = result["scenario"]
        st.metric("Additional theoretical canopy", f"{scenario['additional_canopy_pct']:.2f}%")
        st.metric("Managed rainfall", f"{scenario['managed_rainwater_m3']:,.2f} m³")
        st.metric("Daily demand", f"{scenario['daily_demand_l']:,.0f} L")
        show_map(blocks, "priority", selected, scenario["tree_points"], saved[1])
        for limitation in result["limitations"]:
            st.caption(limitation)
    with st.expander("Water intervention assumptions"):
        st.dataframe(WATER_OPTIONS)

elif page == "Investment allocation":
    st.header("Investment allocation")
    with st.form("allocation"):
        budget = st.number_input("Budget (PKR)", 0, 10_000_000_000, 10_000_000, step=100_000)
        types = st.multiselect("Interventions", list(INTERVENTIONS), default=list(INTERVENTIONS))
        run = st.form_submit_button("Optimize allocation")
    if run:
        if not types:
            st.warning("Select at least one intervention.")
        else:
            try:
                result = allocate(blocks, budget, types)
                st.metric("Allocated budget (PKR)", f"{result['spent']:,}")
                st.metric("Screening benefit", f"{result['benefit']:,.2f}")
                st.dataframe(result["allocations"])
            except RuntimeError as exc:
                st.error(str(exc))
    st.caption("Costs and benefit weights are planning assumptions. Obtain local quotations.")

elif page == "AI copilot":
    st.header("AI copilot")
    external = bool(os.getenv("GEMINI_API_KEY"))
    st.caption("Gemini receives the selected block, provenance and question when you submit."
               if external else "Offline assessment uses the selected block's available indicators.")
    with st.form("copilot"):
        question = st.text_area("Planning question", max_chars=1000)
        run = st.form_submit_button("Assess selected block")
    if run:
        try:
            response = copilot(CopilotRequest(block_id=selected, question=question))
            st.write(response["text"])
            st.caption("Suggested intervention · " + response["intervention"] + " · " + response["mode"])
        except HTTPException as exc:
            st.warning(str(exc.detail))

elif page == "Data sources":
    show_sources(blocks)

elif page == "Municipal report":
    st.header("Municipal screening report")
    lines = ["# SiteWise municipal screening report", "", data["name"], "",
             str(data["metadata"].get("status", "")), str(data["metadata"].get("note", "")), "",
             "| Block | Priority | Area (ha) |", "| --- | ---: | ---: |"]
    for b in sorted(blocks, key=lambda item: (item["priority"] is None, -(item["priority"] or 0))):
        label = b["id"].replace("|", " ").replace("\n", " ")
        priority = "Unavailable" if b["priority"] is None else f"{b['priority']:.1f}"
        lines.append(f"| {label} | {priority} | {b['area_ha']:.2f} |")
    lines += ["", "Screening scores require local verification before investment."]
    report = "\n".join(lines)
    st.markdown(report)
    st.download_button("Download report", report, file_name="sitewise-report.md", mime="text/markdown")
