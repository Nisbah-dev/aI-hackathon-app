import type { Geometry } from 'geojson';
export type Block = {
  id: string; area_ha: number; ndvi: number | null; lst_c: number | null;
  heat_score: number | null; green_gap: number | null; water_constraint: number | null;
  environmental_pressure: number | null; feasibility: number | null; environmental_need: number | null;
  priority: number | null; rank: number | null; geometry: Geometry;
  field_sources?: Record<string, {source: string; updated_at: string}>;
};
export const mapMetrics = [
  ['Investment priority', 'priority'], ['Heat exposure', 'heat_score'], ['Green-cover gap', 'green_gap'],
  ['Water constraint', 'water_constraint'], ['Environmental pressure', 'environmental_pressure'],
  ['Implementation feasibility', 'feasibility'], ['Environmental need', 'environmental_need']
] as const;
export type Area = { name: string; metadata: Record<string, string>; blocks: Block[] };
export type Allocation = { block_id: string; intervention: string; units: number; cost: number; benefit: number };
export type Result = { allocations: Allocation[]; spent: number; benefit: number };
export const money = (value: number) => 'PKR ' + new Intl.NumberFormat('en-PK', { maximumFractionDigits: 0 }).format(value);
export const priorityColor = (p: number | null) => p === null ? '#a3aab0' : p >= 70 ? '#b94d37' : p >= 55 ? '#df8250' : p >= 40 ? '#e8b85d' : '#74a68b';
export const metricColor = (p: number | null, metric: string) => {
  if (metric !== 'Implementation feasibility' || p === null) return priorityColor(p);
  return p >= 70 ? '#74a68b' : p >= 55 ? '#e8b85d' : p >= 40 ? '#df8250' : '#b94d37';
};
