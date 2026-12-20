CREATE EXTENSION IF NOT EXISTS postgis;
CREATE TABLE study_areas (
  id text PRIMARY KEY, name text NOT NULL, metadata jsonb NOT NULL
);
CREATE TABLE planning_blocks (
  area_id text REFERENCES study_areas(id) ON DELETE CASCADE,
  id text NOT NULL, properties jsonb NOT NULL,
  geom geometry(Geometry, 4326) NOT NULL,
  PRIMARY KEY (area_id, id),
  CHECK (ST_IsValid(geom) AND NOT ST_IsEmpty(geom)
    AND GeometryType(geom) IN ('POLYGON', 'MULTIPOLYGON'))
);
CREATE INDEX planning_blocks_geom_idx ON planning_blocks USING GIST (geom);
