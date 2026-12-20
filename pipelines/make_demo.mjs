// Keep the OSM-derived geometry. Indicator values are synthetic for UI demonstrations.
import { readFileSync, writeFileSync } from 'node:fs';
const source = JSON.parse(readFileSync(new URL('../data/osm_blocks.geojson', import.meta.url), 'utf8'));
const features = source.features.map((feature, i) => ({
  type: 'Feature',
  geometry: feature.geometry,
  properties: {
    id: feature.properties.id,
    area_ha: feature.properties.area_ha,
    ndvi: +(0.19 + ((i * 7) % 19) / 50).toFixed(2),
    lst_c: +(29 + ((i * 11) % 23) * 0.55).toFixed(1),
    water_constraint: 30 + ((i * 13) % 60),
    environmental_pressure: 35 + ((i * 17) % 60),
    feasibility: 55 + ((i * 9) % 40)
  }
}));
writeFileSync(new URL('../data/demo.geojson', import.meta.url), JSON.stringify({
  type: 'FeatureCollection', name: 'E-11, Islamabad',
  metadata: {
    status: 'OSM boundary · illustrative indicators',
    source: 'OpenStreetMap via Nominatim, E-11 Islamabad',
    note: 'Conceptual blocks clipped to an OSM geocoded boundary. All environmental scores and indicators are synthetic.'
  },
  features
}, null, 2));
