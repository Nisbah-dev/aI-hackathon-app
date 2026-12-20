import { useEffect, useMemo, useState } from 'react';
import { BarChart3, Droplets, Leaf, Wallet } from 'lucide-react';
import { api } from './api';
import { PlanningMap } from './PlanningMap';
import { type Area, type Result, mapMetrics, money } from './types';

type Intervention = 'None' | 'Rain garden' | 'Permeable surface' | 'Rainwater harvesting' | 'Shade structures';
export type ScenarioInputs = {
  tree_count: number; canopy_radius_m: number; intervention: Intervention; intervention_area_m2: number;
  rainfall_mm: number; population: number; litres_per_person_day: number;
  source_shares: { Municipal: number; Groundwater: number; Tanker: number };
};
type Inputs = ScenarioInputs;
type Preview = {
  block_id: string;
  baseline: { priority: number | null; environmental_need: number | null; water_constraint: number | null };
  scenario: { placed_trees: number; additional_canopy_pct: number; managed_rainwater_m3: number;
    daily_demand_l: number; annual_demand_l: number; tree_points: number[][];
    source_daily_l: Record<string, number> };
  limitations: string[];
};
type WaterOption = { name: string; unit: string; cost_pkr: number; note: string };
const initial: Inputs = {
  tree_count: 50, canopy_radius_m: 3, intervention: 'None', intervention_area_m2: 0,
  rainfall_mm: 25, population: 500, litres_per_person_day: 120,
  source_shares: { Municipal: 50, Groundwater: 35, Tanker: 15 }
};
const packages = ['Trees', 'Permeable surface', 'Shade structures'];
const tabs = ['Environmental profile', 'Water intelligence', 'Investment allocation'] as const;
const fmt = (n: number) => new Intl.NumberFormat('en-PK', { maximumFractionDigits: 1 }).format(n);

export function ScenarioAnalytics({ area, selected, onSelect, onReview, active }: {
  area: Area; selected: string; active: boolean; onSelect: (id: string) => void; onReview: (inputs: ScenarioInputs) => void;
}) {
  const [tab, setTab] = useState('Environmental profile');
  const [layer, setLayer] = useState('Environmental need');
  const [inputs, setInputs] = useState<Inputs>(initial);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [previewKey, setPreviewKey] = useState('');
  const [error, setError] = useState('');
  const [saved, setSaved] = useState<Preview[]>([]);
  const [budget, setBudget] = useState(5000000);
  const [types, setTypes] = useState(packages);
  const [allocation, setAllocation] = useState<Result | null>(null);
  const [allocationRevision, setAllocationRevision] = useState('');
  const [allocBusy, setAllocBusy] = useState(false);
  const [allocError, setAllocError] = useState('');
  const [waterOptions, setWaterOptions] = useState<WaterOption[]>([]);
  const block = area.blocks.find(b => b.id === selected);
  const metric = mapMetrics.find(([label]) => label === layer)?.[1] ?? 'environmental_need';
  const values = area.blocks.map(b => b[metric]).filter((v): v is number => v !== null);
  const areaMean = values.length ? values.reduce((a, b) => a + b, 0) / values.length : null;
  const shareTotal = Object.values(inputs.source_shares).reduce((a, b) => a + b, 0);
  const key = useMemo(() => JSON.stringify({ selected, inputs, revision: area.metadata.revision }),
    [selected, inputs, area.metadata.revision]);
  const current = previewKey === key ? preview : null;

  useEffect(() => {
    let live = true;
    void api<WaterOption[]>('/api/scenarios/water-options').then(v => { if (live) setWaterOptions(v); })
      .catch(() => { /* The demand calculator remains available without the catalogue. */ });
    return () => { live = false; };
  }, []);

  useEffect(() => {
    let live = true;
    if (!active || !selected || Math.abs(shareTotal - 100) > 0.01) return () => { live = false; };
    const timer = window.setTimeout(() => {
      void api<Preview>('/api/scenarios/preview', { block_id: selected, ...inputs,
        intervention_area_m2: inputs.intervention === 'None' ? 0 : inputs.intervention_area_m2 })
        .then(value => { if (live) { setPreview(value); setPreviewKey(key); setError(''); } })
        .catch((e: Error) => { if (live) { setError(e.message); setPreviewKey(key); setPreview(null); } });
    }, 350);
    return () => { live = false; window.clearTimeout(timer); };
  }, [active, selected, inputs, key, shareTotal]);

  function update<K extends keyof Inputs>(field: K, value: Inputs[K]) {
    setInputs(old => ({ ...old, [field]: value }));
  }
  function number(field: 'tree_count' | 'canopy_radius_m' | 'intervention_area_m2' | 'rainfall_mm' |
    'population' | 'litres_per_person_day', value: string, min: number, max: number) {
    const n = Math.min(max, Math.max(min, Number(value) || 0));
    update(field, field === 'tree_count' || field === 'population' ? Math.round(n) : n);
  }
  async function optimize() {
    setAllocBusy(true); setAllocError(''); setAllocation(null);
    try {
      const value = await api<Result>('/api/scenarios', { budget: Math.round(budget), types });
      setAllocation(value); setAllocationRevision(area.metadata.revision ?? '0');
    }
    catch (e) { setAllocError((e as Error).message); }
    finally { setAllocBusy(false); }
  }
  return <div className="scenario-page">
    <div className="scenario-tabs" role="tablist" aria-label="Scenario analytics" onKeyDown={e => {
      const index = tabs.findIndex(t => t === tab);
      const next = e.key === 'ArrowRight' ? (index + 1) % tabs.length :
        e.key === 'ArrowLeft' ? (index + tabs.length - 1) % tabs.length :
        e.key === 'Home' ? 0 : e.key === 'End' ? tabs.length - 1 : -1;
      if (next < 0) return;
      e.preventDefault(); setTab(tabs[next]);
      e.currentTarget.querySelectorAll<HTMLButtonElement>('[role="tab"]')[next]?.focus();
    }}>
      {([['Environmental profile', Leaf], ['Water intelligence', Droplets], ['Investment allocation', Wallet]] as const)
        .map(([name, Icon], index) => <button key={name} role="tab" id={'scenario-tab-' + index}
          aria-controls="scenario-panel" tabIndex={tab === name ? 0 : -1} aria-selected={tab === name}
          onClick={() => setTab(name)}><Icon size={17}/>{name}</button>)}
    </div>
    <div role="tabpanel" id="scenario-panel" aria-labelledby={'scenario-tab-' + tabs.findIndex(t => t === tab)}>
      {tab === 'Environmental profile' && <>
        <div className="workspace-grid">
          <section className="card map-card">
            <div className="card-header"><div><div className="section-kicker">SCENARIO MAP</div><h2>Environmental profile</h2></div>
              <label className="layer-select"><select aria-label="Scenario map layer" value={layer} onChange={e => setLayer(e.target.value)}>
                {mapMetrics.map(([label]) => <option key={label}>{label}</option>)}</select></label></div>
            <div className="map-wrap"><PlanningMap blocks={area.blocks} selected={selected} onSelect={onSelect} metric={layer}
              revision={area.metadata.revision} trees={current?.scenario.tree_points} radius={inputs.canopy_radius_m}/></div>
            <div className="map-foot">Select a block. Green circles show illustrative tree placement.</div>
          </section>
          <section className="card form-card"><div className="section-kicker">BLOCK PROFILE</div><h2>Baseline indicators</h2>
            <label className="field-label">Planning block<select value={selected} onChange={e => onSelect(e.target.value)}>
              {area.blocks.map(b => <option key={b.id}>{b.id}</option>)}</select></label>
            {mapMetrics.map(([label, field]) => <div className="measure" key={field}><span>{label}</span>
              <b>{block?.[field]?.toFixed(1) ?? 'Unavailable'}</b></div>)}
            <p className="muted">Scores are screening indicators on a 0–100 scale.</p>
            <div className="section-kicker">SELECTED LAYER COMPARISON</div>
            {[['Selected block', block?.[metric] ?? null], ['Area mean', areaMean]].map(([label, value]) =>
              <div className="water-bar" key={String(label)}><div className="measure"><span>{label}</span>
                <b>{typeof value === 'number' ? value.toFixed(1) : 'Unavailable'}</b></div>
                <div className="track"><i style={{ width: (typeof value === 'number' ? value : 0) + '%', background: '#4d8564' }}/></div>
              </div>)}
          </section>
        </div>
        <div className="lab-grid ranking">
          <section className="card form-card"><div className="section-kicker">PROPOSED INTERVENTION</div><h2>Scenario controls</h2>
            <label className="field-label">Tree count<input type="number" min="0" max="500" step="1" value={inputs.tree_count}
              onChange={e => number('tree_count', e.target.value, 0, 500)}/></label>
            <label className="field-label">Canopy radius (m)<input type="number" min=".5" max="20" step=".5" value={inputs.canopy_radius_m}
              onChange={e => number('canopy_radius_m', e.target.value, .5, 20)}/></label>
            <label className="field-label">Additional intervention<select value={inputs.intervention}
              onChange={e => update('intervention', e.target.value as Intervention)}>
              {(['None', 'Rain garden', 'Permeable surface', 'Rainwater harvesting', 'Shade structures'] as const)
                .map(t => <option key={t}>{t}</option>)}</select></label>
            {inputs.intervention !== 'None' && <label className="field-label">Intervention area (m²)
              <input type="number" min="0" max="1000000" value={inputs.intervention_area_m2}
                onChange={e => number('intervention_area_m2', e.target.value, 0, 1000000)}/></label>}
            {inputs.intervention !== 'None' && <label className="field-label">Rainfall event (mm)
              <input type="number" min="0" max="1000" value={inputs.rainfall_mm}
                onChange={e => number('rainfall_mm', e.target.value, 0, 1000)}/></label>}
          </section>
          <section className="card form-card"><div className="section-kicker">BASELINE AND PROPOSAL</div><h2>Scenario comparison</h2>
            {error && previewKey === key && <p role="alert" className="source-error">{error}</p>}
            {!current && <p className="muted">Update valid inputs to calculate the scenario.</p>}
            {current && <>
              <div className="result-summary"><div><small>Additional canopy</small><b>{current.scenario.additional_canopy_pct}%</b></div>
                <div><small>Managed rainwater / event</small><b>{fmt(current.scenario.managed_rainwater_m3)} m³</b></div></div>
              <p className="muted">{current.scenario.placed_trees} of {inputs.tree_count} trees fit the illustrative grid. Baseline canopy and runoff are unknown.</p>
              <button className="outline-button" disabled={saved.length >= 3}
                onClick={() => setSaved(old => [...old, current])}>Save comparison ({saved.length}/3)</button>
              <button className="outline-button review-button" onClick={() => onReview({
                ...inputs, intervention_area_m2: inputs.intervention === 'None' ? 0 : inputs.intervention_area_m2
              })}>Review with copilot</button>
              <details className="scenario-notes"><summary>Assumptions and limitations</summary>
                <ul>{current.limitations.map(l => <li key={l}>{l}</li>)}</ul></details>
            </>}
            {saved.length > 0 && <div className="table-wrap"><table><thead><tr><th>Scenario</th><th>Trees</th><th>Canopy</th><th>Water</th><th/></tr></thead>
              <tbody>{saved.map((s, i) => <tr key={i}><td>{s.block_id} · {i+1}</td><td>{s.scenario.placed_trees}</td>
                <td>{s.scenario.additional_canopy_pct}%</td><td>{fmt(s.scenario.managed_rainwater_m3)} m³</td>
                <td><button className="text-button" onClick={() => setSaved(old => old.filter((_, j) => j !== i))}>Remove</button></td></tr>)}</tbody></table></div>}
          </section>
        </div>
      </>}
      {tab === 'Water intelligence' && <div className="lab-grid">
        <section className="card form-card"><div className="section-kicker">WATER ASSUMPTIONS</div><h2>Demand inputs</h2>
          <label className="field-label">Planning block<select value={selected} onChange={e => onSelect(e.target.value)}>
            {area.blocks.map(b => <option key={b.id}>{b.id}</option>)}</select></label>
          <label className="field-label">Assumed population<input type="number" min="0" max="10000000" value={inputs.population}
            onChange={e => number('population', e.target.value, 0, 10000000)}/></label>
          <label className="field-label">Litres per person per day<input type="number" min="0" max="1000" value={inputs.litres_per_person_day}
            onChange={e => number('litres_per_person_day', e.target.value, 0, 1000)}/></label>
          {(Object.keys(inputs.source_shares) as (keyof Inputs['source_shares'])[]).map(source =>
            <label className="field-label" key={source}>{source} share (%)<input type="number" min="0" max="100"
              value={inputs.source_shares[source]} onChange={e => update('source_shares', {
                ...inputs.source_shares, [source]: Math.min(100, Math.max(0, Number(e.target.value) || 0))
              })}/></label>)}
          {Math.abs(shareTotal - 100) > .01 && <p role="alert" className="source-error">Shares total {shareTotal}%. Set them to 100%.</p>}
        </section>
        <section className="card form-card"><div className="section-kicker">WATER PROFILE</div><h2>{selected}</h2>
          <div className="result-summary"><div><small>Daily demand</small><b>{fmt(inputs.population * inputs.litres_per_person_day)} L</b></div>
            <div><small>Annual demand</small><b>{fmt(inputs.population * inputs.litres_per_person_day * 365)} L</b></div></div>
          <div className="section-kicker">ASSUMED SOURCE DEPENDENCY</div>
          {Math.abs(shareTotal - 100) <= .01 && (Object.keys(inputs.source_shares) as (keyof Inputs['source_shares'])[]).map(s =>
            <div className="water-bar" key={s}><div className="measure"><span>{s}</span><b>{inputs.source_shares[s]}%</b></div>
              <div className="track"><i style={{width: inputs.source_shares[s] + '%', background: '#4c8b91'}}/></div></div>)}
          <p className="muted">Water constraint screening score · {block?.water_constraint ?? 'Unavailable'}</p>
          <div className="notice">Groundwater levels, quality, aquifer characteristics, recharge and surface-water availability have not been verified. Demand and source shares are editable assumptions.</div>
          <div className="section-kicker">CONSERVATION OPTIONS</div>
          <p className="muted">Illustrative rates in PKR. Obtain local quotations before budgeting.</p>
          {waterOptions.map(option => <div className="measure" key={option.name}><span>{option.name}</span>
            <b>{money(option.cost_pkr)} / {option.unit}</b></div>)}
          {waterOptions.map(option => <p className="source-note" key={option.name}>{option.name} · {option.note}</p>)}
        </section>
      </div>}
      {tab === 'Investment allocation' && <>
        <div className="lab-grid">
          <section className="card form-card"><div className="section-kicker">ALLOCATION INPUTS</div><h2>Budget and packages</h2>
            <label className="field-label">Budget (PKR)<input type="number" min="0" max="10000000000" value={budget} disabled={allocBusy}
              onChange={e => { setBudget(Math.min(10000000000, Math.max(0, Number(e.target.value) || 0))); setAllocation(null); }}/></label>
            {packages.map(t => <label className="check-row" key={t}><input type="checkbox" disabled={allocBusy} checked={types.includes(t)}
              onChange={() => { setTypes(old => old.includes(t) ? old.filter(x => x !== t) : [...old, t]); setAllocation(null); }}/>{t}</label>)}
            <button className="primary full" disabled={allocBusy || !types.length} onClick={() => void optimize()}>
              {allocBusy ? 'Optimizing…' : 'Optimize allocation'}</button>
            <p className="muted">Indicative costs and benefits. At most one package per block.</p>
          </section>
          <section className="card form-card"><div className="section-kicker">ALLOCATION OUTPUT</div><h2>Funding plan</h2>
            {allocError && <p role="alert" className="source-error">{allocError}</p>}
            {!allocation || allocationRevision !== (area.metadata.revision ?? '0') ? <p className="muted">Run the optimizer to see a funding plan for the current data.</p> : <>
              <div className="result-summary"><div><small>Allocated</small><b>{money(allocation.spent)}</b></div>
                <div><small>Remaining</small><b>{money(budget - allocation.spent)}</b></div></div>
              {allocation.allocations.length === 0 && <p>No packages fit this budget.</p>}
              <div className="table-wrap"><table><thead><tr><th>Block</th><th>Package</th><th>Cost</th></tr></thead>
                <tbody>{allocation.allocations.map(a => <tr key={a.block_id}><td><button className="text-button"
                  onClick={() => onSelect(a.block_id)}>{a.block_id}</button></td><td>{a.intervention}</td><td>{money(a.cost)}</td></tr>)}</tbody></table></div>
            </>}
          </section>
        </div>
        {allocation && allocationRevision === (area.metadata.revision ?? '0') && <section className="card ranking"><div className="card-header"><div className="section-kicker">FUNDED BLOCKS</div><BarChart3 size={18}/></div>
          <div className="map-wrap"><PlanningMap blocks={area.blocks} selected={selected} onSelect={onSelect}
            funded={allocation.allocations.map(a => a.block_id)} revision={area.metadata.revision}/></div></section>}
      </>}
    </div>
  </div>;
}
