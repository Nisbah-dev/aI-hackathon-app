"""Folium map with an in-frame bridge for the React workspace."""

import html

import folium
from branca.element import MacroElement
from jinja2 import Template
from shapely.geometry import shape


class WorkspaceBridge(MacroElement):
    def __init__(self, map_name, layer_name, osm_boundary=False):
        super().__init__()
        self.map_name = map_name
        self.layer_name = layer_name
        self.osm_boundary = osm_boundary
        self._template = Template("""
        {% macro script(this, kwargs) %}
        (function() {
          const map = {{ this.map_name }};
          const layer = {{ this.layer_name }};
          {% if this.osm_boundary %}
          map.attributionControl.addAttribution('Boundary © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>');
          {% endif %}
          let state = {selected: '', metric: 'Investment priority', funded: null};
          const treeOverlay = L.layerGroup().addTo(map);
          function color(value) {
            if (state.metric === 'Implementation feasibility' && value != null) {
              return value >= 70 ? '#74a68b' : value >= 55 ? '#e8b85d' :
                value >= 40 ? '#df8250' : '#b94d37';
            }
            return value == null ? '#a3aab0' : value >= 70 ? '#b94d37' :
              value >= 55 ? '#df8250' : value >= 40 ? '#e8b85d' : '#74a68b';
          }
          function style(feature) {
            const p = feature.properties;
            const fields = {'Heat exposure': 'heat_score', 'Green-cover gap': 'green_gap',
              'Water constraint': 'water_constraint', 'Environmental pressure': 'environmental_pressure',
              'Implementation feasibility': 'feasibility', 'Environmental need': 'environmental_need',
              'Investment priority': 'priority'};
            const value = p[fields[state.metric]];
            const fill = state.funded ? (state.funded.includes(p.id) ? '#397b57' : '#a3aab0') : color(value);
            return {color: p.id === state.selected ? '#173d32' : '#ffffff',
              weight: p.id === state.selected ? 4 : 1.5, fillColor: fill, fillOpacity: 0.74};
          }
          layer.eachLayer(function(featureLayer) {
            featureLayer.on('click', function() {
              window.parent.postMessage({type: 'sitewise:select', id: featureLayer.feature.properties.id}, window.location.origin);
            });
          });
          window.addEventListener('message', function(event) {
            if (event.source !== window.parent || event.origin !== window.location.origin ||
                !event.data || event.data.type !== 'sitewise:state') return;
            state = event.data.state;
            layer.setStyle(style);
            treeOverlay.clearLayers();
            if (Array.isArray(state.trees) && Number.isFinite(state.radius)) {
              state.trees.slice(0, 500).forEach(function(p) {
                if (Array.isArray(p) && p.length === 2 && p.every(Number.isFinite)) {
                  L.circle(p, {radius: state.radius, color: '#174d31', fillColor: '#81d68b',
                    fillOpacity: 0.7, weight: 1, interactive: false}).addTo(treeOverlay);
                }
              });
            }
          });
          window.parent.postMessage({type: 'sitewise:ready'}, window.location.origin);
        })();
        {% endmacro %}
        """)


def render_map(blocks, metadata):
    bounds = [shape(b["geometry"]).bounds for b in blocks]
    west, south = min(b[0] for b in bounds), min(b[1] for b in bounds)
    east, north = max(b[2] for b in bounds), max(b[3] for b in bounds)
    m = folium.Map(
        location=[(south + north) / 2, (west + east) / 2], tiles=None, control_scale=True, prefer_canvas=True
    )
    folium.TileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        name="Satellite imagery",
        attr="Esri, DigitalGlobe, GeoEye, i-cubed, USDA FSA, USGS, AEX, Getmapping, Aerogrid, IGN, IGP, swisstopo and the GIS User Community",
        max_zoom=20,
    ).add_to(m)
    folium.TileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        name="Street map",
        attr="Esri, DeLorme, HERE, USGS, Intermap, iPC, NRCAN, Esri Japan, METI, Esri China (Hong Kong), Esri Thailand, MapmyIndia, TomTom",
        max_zoom=20,
        show=False,
    ).add_to(m)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap street", show=False).add_to(m)
    features = []
    for b in blocks:
        metrics = (
            "heat_score",
            "green_gap",
            "water_constraint",
            "environmental_pressure",
            "feasibility",
            "environmental_need",
            "priority",
        )
        labels = {key + "_label": "Unavailable" if b[key] is None else f"{b[key]:.1f}/100" for key in metrics}
        features.append(
            {
                "type": "Feature",
                "geometry": b["geometry"],
                "properties": {
                    "id": b["id"],
                    "label": html.escape(b["id"]),
                    **{key: b[key] for key in metrics},
                    **labels,
                    "score_label": "Unavailable" if b["priority"] is None else f"{b['priority']:.1f}/100",
                    "heat_label": "Unavailable" if b["lst_c"] is None else f"{b['lst_c']:.1f} °C",
                    "ndvi_label": "Unavailable" if b["ndvi"] is None else f"{b['ndvi']:.2f}",
                },
            }
        )

    def initial_style(feature):
        p = feature["properties"]["priority"]
        color = (
            "#a3aab0"
            if p is None
            else "#b94d37"
            if p >= 70
            else "#df8250"
            if p >= 55
            else "#e8b85d"
            if p >= 40
            else "#74a68b"
        )
        return {"color": "#ffffff", "weight": 1.5, "fillColor": color, "fillOpacity": 0.74}

    layer = folium.GeoJson(
        {"type": "FeatureCollection", "features": features},
        name="Planning blocks",
        control=False,
        style_function=initial_style,
        tooltip=folium.GeoJsonTooltip(
            fields=[
                "label",
                "heat_score_label",
                "green_gap_label",
                "water_constraint_label",
                "environmental_pressure_label",
                "feasibility_label",
                "environmental_need_label",
                "priority_label",
                "heat_label",
                "ndvi_label",
            ],
            aliases=[
                "Block",
                "Heat exposure",
                "Green-cover gap",
                "Water constraint",
                "Environmental pressure",
                "Implementation feasibility",
                "Environmental need",
                "Investment priority",
                "Surface temperature",
                "NDVI",
            ],
        ),
    ).add_to(m)
    folium.LayerControl(collapsed=True).add_to(m)
    m.fit_bounds([[south, west], [north, east]], padding=(24, 24))
    WorkspaceBridge(
        m.get_name(), layer.get_name(), "OpenStreetMap" in str(metadata.get("source", ""))
    ).add_to(m)
    return m.get_root().render()
