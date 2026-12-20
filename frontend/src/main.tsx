import { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import { Activity, ArrowDownToLine, ArrowRight, BarChart3, Check, ChevronRight, Droplets, Layers3,
  Leaf, Map, MapPin, PanelLeft, Settings, Sparkles, Sprout, ThermometerSun, Trees, Wallet, X } from 'lucide-react';
import { api, ApiError, setAdminToken } from './api';
import { SourcesSettings } from './SourcesSettings';
import { ScenarioAnalytics, type ScenarioInputs } from './ScenarioAnalytics';
import { PlanningMap } from './PlanningMap';
import { type Area, type Result, mapMetrics, metricColor, money, priorityColor } from './types';
import './style.css';

type View = 'Workspace' | 'Scenario analytics' | 'Investment lab' | 'AI copilot' | 'Settings';
const navigation = [
  { label: 'Workspace' as const, icon: Map },
  { label: 'Scenario analytics' as const, icon: BarChart3 },
  { label: 'Investment lab' as const, icon: Wallet },
  { label: 'AI copilot' as const, icon: Sparkles },
  { label: 'Settings' as const, icon: Settings }
];
const interventionTypes = ['Trees', 'Permeable surface', 'Shade structures'];

function App() {
  const [area, setArea] = useState<Area | null>(null);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [loginRequired, setLoginRequired] = useState(false);
  const [workspaceToken, setWorkspaceToken] = useState('');
  const [protectedWorkspace, setProtectedWorkspace] = useState(false);
  const [signingIn, setSigningIn] = useState(false);
  const [view, setView] = useState<View>('Workspace');
  const [selected, setSelected] = useState('');
  const [layer, setLayer] = useState('Investment priority');
  const [budget, setBudget] = useState(5000000);
  const [types, setTypes] = useState(interventionTypes);
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [copilot, setCopilot] = useState('');
  const [suggested, setSuggested] = useState('');
  const [copilotScenario, setCopilotScenario] = useState<ScenarioInputs | null>(null);
  const [question, setQuestion] = useState('');
  const [copilotBusy, setCopilotBusy] = useState(false);
  const copilotRequest = useRef(0);
  const allocationRequest = useRef(0);
  const [menu, setMenu] = useState(false);
  const [collapsed, setCollapsed] = useState(() => {
    try { return localStorage.getItem('sitewise.sidebar.collapsed') === 'true'; } catch { return false; }
  });
  const [mobile, setMobile] = useState(() => window.matchMedia('(max-width: 850px)').matches);
  const mobileToggle = useRef<HTMLButtonElement>(null);
  const sidebar = useRef<HTMLElement>(null);
  const [scenarioVisited, setScenarioVisited] = useState(false);

  useEffect(() => {
    const query = window.matchMedia('(max-width: 850px)');
    const change = () => { setMobile(query.matches); setMenu(false); };
    query.addEventListener('change', change);
    return () => query.removeEventListener('change', change);
  }, []);
  useEffect(() => {
    try { localStorage.setItem('sitewise.sidebar.collapsed', String(collapsed)); } catch { /* Storage may be disabled. */ }
  }, [collapsed]);
  useEffect(() => {
    if (!mobile || !menu) return;
    const previous = document.body.style.overflow;
    const toggle = mobileToggle.current;
    document.body.style.overflow = 'hidden';
    sidebar.current?.querySelector<HTMLButtonElement>('button')?.focus();
    function handleKey(event: KeyboardEvent) {
      if (event.key === 'Escape') { setMenu(false); return; }
      if (event.key !== 'Tab') return;
      const buttons = Array.from(sidebar.current?.querySelectorAll<HTMLButtonElement>('button') ?? []);
      if (!buttons.length) return;
      if (event.shiftKey && document.activeElement === buttons[0]) {
        event.preventDefault(); buttons[buttons.length - 1].focus();
      } else if (!event.shiftKey && document.activeElement === buttons[buttons.length - 1]) {
        event.preventDefault(); buttons[0].focus();
      }
    }
    window.addEventListener('keydown', handleKey);
    return () => {
      document.body.style.overflow = previous;
      window.removeEventListener('keydown', handleKey);
      toggle?.focus();
    };
  }, [mobile, menu]);

  useEffect(() => {
    let live = true;
    setError('');
    api<Area>('/api/area').then(a => {
      if (live) {
        const best = [...a.blocks].sort((x, y) => (y.priority ?? -1) - (x.priority ?? -1))[0];
        setArea(a); setSelected(best?.id ?? '');
      }
    }).catch(e => {
      if (live) {
        if (e instanceof ApiError && e.status === 401) setLoginRequired(true);
        else setError(e.message);
      }
    });
    return () => { live = false; };
  }, [attempt]);

  useEffect(() => {
    if (!area) return;
    let live = true;
    void api<{protected: boolean}>('/api/session/status').then(s => { if (live) setProtectedWorkspace(s.protected); })
      .catch(() => { /* The workspace refresh will handle an expired session. */ });
    return () => { live = false; };
  }, [area]);

  const revision = area?.metadata.revision ?? '0';
  useEffect(() => {
    let live = true;
    const timer = window.setInterval(() => {
      void api<{revision: string}>('/api/data-version').then(async version => {
        if (!live || version.revision === revision) return;
        const updated = await api<Area>('/api/area?t=' + Date.now());
        if (live) {
          allocationRequest.current += 1; copilotRequest.current += 1;
          setBusy(false); setCopilotBusy(false); setArea(updated); setResult(null);
          setCopilot(''); setSuggested(''); setCopilotScenario(null);
        }
      }).catch((e: unknown) => {
        if (live && e instanceof ApiError && e.status === 401) {
          copilotRequest.current += 1; allocationRequest.current += 1;
          setArea(null); setLoginRequired(true); setResult(null); setCopilot(''); setCopilotScenario(null);
          setSuggested(''); setQuestion(''); setScenarioVisited(false); setProtectedWorkspace(false); setAdminToken('');
        }
      });
    }, 30000);
    return () => { live = false; window.clearInterval(timer); };
  }, [revision]);

  const block = area?.blocks.find(b => b.id === selected);
  const ranked = useMemo(() => [...(area?.blocks ?? [])].filter(b => b.priority !== null)
    .sort((a, b) => (b.priority ?? 0) - (a.priority ?? 0)), [area]);
  const funded = useMemo(() => result?.allocations.map(a => a.block_id), [result]);
  function navigate(v: View) {
    if (v === 'Scenario analytics') setScenarioVisited(true);
    setView(v); setMenu(false); setError('');
  }
  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSigningIn(true); setError('');
    try {
      await api('/api/session', { token: workspaceToken });
      setWorkspaceToken(''); setLoginRequired(false); setAttempt(a => a + 1);
    } catch (e) { setError((e as Error).message); }
    finally { setSigningIn(false); }
  }
  async function signOut() {
    try {
      await api('/api/session/logout', {});
      copilotRequest.current += 1; allocationRequest.current += 1;
      setArea(null); setResult(null); setCopilot(''); setSuggested(''); setCopilotScenario(null);
      setQuestion(''); setScenarioVisited(false); setAdminToken(''); setLoginRequired(true);
      setProtectedWorkspace(false); setView('Workspace'); setError('');
    } catch (e) { setError((e as Error).message); }
  }
  async function refreshArea() {
    const updated = await api<Area>('/api/area?t=' + Date.now());
    allocationRequest.current += 1; copilotRequest.current += 1;
    setBusy(false); setCopilotBusy(false); setCopilotScenario(null);
    setArea(updated); setResult(null); setCopilot(''); setSuggested('');
    if (!updated.blocks.some(b => b.id === selected)) setSelected(updated.blocks[0]?.id ?? '');
  }
  function clearCopilot() {
    copilotRequest.current += 1; setCopilotBusy(false); setCopilot(''); setSuggested('');
  }
  function select(id: string) { setSelected(id); clearCopilot(); setCopilotScenario(null); }
  async function runScenario() {
    const request = ++allocationRequest.current;
    setBusy(true); setError(''); setResult(null);
    try {
      const value = await api<Result>('/api/scenarios', { budget, types });
      if (request === allocationRequest.current) setResult(value);
    } catch (e) { if (request === allocationRequest.current) setError((e as Error).message); }
    finally { if (request === allocationRequest.current) setBusy(false); }
  }
  async function askCopilot() {
    const request = ++copilotRequest.current;
    setCopilotBusy(true); setError(''); setCopilot(''); setSuggested('');
    try {
      const answer = await api<{text: string; mode: string; intervention: string}>('/api/copilot', {
        block_id: selected, question,
        scenario: copilotScenario ? { block_id: selected, ...copilotScenario } : null
      });
      if (request !== copilotRequest.current) return;
      setSuggested(answer.intervention);
      setCopilot(answer.text + (answer.mode === 'template' ? '\n\nAnalysis template · Gemini is not configured.' : '\n\nGenerated with Gemini · Review before use.'));
    } catch (e) { if (request === copilotRequest.current) setError((e as Error).message); }
    finally { if (request === copilotRequest.current) setCopilotBusy(false); }
  }
  function changeType(t: string) {
    allocationRequest.current += 1; setBusy(false);
    setTypes(old => old.includes(t) ? old.filter(x => x !== t) : [...old, t]);
    setResult(null);
  }
  return <div className={'shell ' + (collapsed ? 'sidebar-collapsed' : '')}>
    <header className="mobile-header"><button ref={mobileToggle} className="icon-button" onClick={() => setMenu(!menu)}
      aria-label="Toggle navigation" aria-controls="site-sidebar" aria-expanded={menu}>{menu ? <X/> : <PanelLeft/>}</button><b>SiteWise</b></header>
    {mobile && menu && <button className="sidebar-backdrop" aria-label="Close navigation" tabIndex={-1} onClick={() => setMenu(false)}/>}
    <aside id="site-sidebar" ref={sidebar} aria-label="Workspace navigation" role={mobile && menu ? 'dialog' : undefined}
      aria-modal={mobile && menu ? true : undefined} className={'sidebar ' + (menu ? 'open' : '')}>
      <div className="brand"><div className="brand-mark"><Sprout size={27}/></div><div><strong>SiteWise</strong><span>PLANNING INTELLIGENCE</span></div></div>
      {mobile && menu && <button className="drawer-close" onClick={() => setMenu(false)} aria-label="Close navigation"><X size={18}/></button>}
      <div className="nav-label">WORKSPACE</div>
      <nav>{navigation.map(({label, icon: Icon}) => <button key={label} title={label} aria-label={label} aria-current={view === label ? 'page' : undefined}
        className={view === label ? 'nav-item active' : 'nav-item'} onClick={() => navigate(label)}>
        <Icon size={19}/><span>{label}</span>{view === label && <ChevronRight size={15} className="nav-arrow"/>}
      </button>)}</nav>
      <div className="sidebar-bottom"><div className="side-caption">ACTIVE STUDY AREA</div><div className="side-area"><MapPin size={18}/><div><b>{area?.name ?? 'Loading area'}</b><small>Planning workspace</small></div></div></div>
    </aside>
    <main>
      <div className="topbar"><div className="topbar-left">
        <button className="desktop-toggle" aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} aria-controls="site-sidebar"
          aria-expanded={!collapsed} onClick={() => setCollapsed(!collapsed)}><PanelLeft size={19}/></button>
        <div className="crumb"><span>Planning workspace</span><ChevronRight size={14}/><b>{view}</b></div></div>
        <div className="topbar-actions">
          {protectedWorkspace && <button className="outline-button" onClick={() => void signOut()}>Sign out</button>}
          {area && <a className="outline-button" href="/api/report" download="sitewise-report.md"><ArrowDownToLine size={16}/> Export report</a>}
        </div></div>
      <div className="content">
        {!area && (loginRequired ? <section className="card form-card login-card"><h2>Sign in to SiteWise</h2>
          <p className="muted">Enter the workspace token provided by your administrator.</p>
          <form onSubmit={e => void signIn(e)}>
            <label className="field-label">Workspace token<input type="password" autoComplete="current-password" required
              value={workspaceToken} onChange={e => setWorkspaceToken(e.target.value)}/></label>
            {error && <p role="alert" className="source-error">{error}</p>}
            <button className="primary full" disabled={signingIn || !workspaceToken}>Sign in</button>
          </form></section> : error ? <div className="notice error">{error} <button onClick={() => setAttempt(a => a+1)}>Retry</button></div> : <div className="empty">Loading study area…</div>)}
        {area && <>
          <div className="eyebrow"><span className="dot"/> ENVIRONMENTAL PLANNING</div>
          <div className="heading"><div><h1>{view === 'Workspace' ? 'Environmental intelligence' : view}</h1>
            <p>{view === 'Workspace' ? 'Explore environmental conditions and prioritize planning interventions.' :
              view === 'Investment lab' ? 'Allocate a budget across intervention packages and review the results.' :
              view === 'Scenario analytics' ? 'Explore environmental profiles, water assumptions and investment alternatives.' :
              view === 'Settings' ? 'Manage connected sources and update planning data.' : 'Review evidence-based guidance for a selected planning block.'}</p></div>
            <span className="area-pill"><MapPin size={15}/>{area.name}</span></div>
          <div className="notice"><Layers3 size={17}/><span><b>{area.metadata.status ?? 'Dataset'}</b> · {area.metadata.note ?? area.metadata.source ?? 'Review source metadata before use.'}</span></div>
          {error && <div role="alert" className="notice error">{error}</div>}
          {view === 'Workspace' && <>
            <div className="stats">
              <Stat icon={<Layers3/>} label="Planning blocks" value={String(area.blocks.length)} sub="Study area coverage"/>
              <Stat icon={<ThermometerSun/>} label="Mean surface heat" value={mean(area.blocks.map(b => b.lst_c), ' °C')} sub="Across available blocks" tone="warm"/>
              <Stat icon={<Leaf/>} label="Mean NDVI" value={mean(area.blocks.map(b => b.ndvi), '', 2)} sub="Vegetation index"/>
              <Stat icon={<Activity/>} label="Top priority" value={ranked[0]?.priority?.toFixed(1) ?? '—'} sub="Screening score / 100" tone="warm"/>
            </div>
            <div className="workspace-grid">
              <section className="card map-card">
                <div className="card-header"><div><div className="section-kicker">SPATIAL EXPLORER</div><h2>Planning map</h2></div>
                  <label className="layer-select"><Layers3 size={16}/><select value={layer} onChange={e => setLayer(e.target.value)} aria-label="Map layer">
                    {mapMetrics.map(([label]) => <option key={label}>{label}</option>)}</select></label></div>
                <div className="map-wrap"><Suspense fallback={<div className="empty">Loading map…</div>}><PlanningMap blocks={area.blocks} selected={selected} onSelect={select} metric={layer} revision={area.metadata.revision}/></Suspense>
                  <div className="legend"><b>{layer} score</b><div className="legend-items">
                    {[['Low', 20], ['Moderate', 45], ['High', 60], ['Very high', 75]].map(([name, n]) =>
                      <span key={name}><i style={{background: metricColor(Number(n), layer)}}/>{name}</span>)}
                    <span><i style={{background: priorityColor(null)}}/>No data</span></div></div></div>
                <div className="map-foot"><MapPin size={15}/> Select a block to inspect its indicators</div>
              </section>
              <section className="card detail-card">
                <div className="section-kicker">BLOCK INSPECTOR</div><h2>{block?.id ?? 'Select a block'}</h2>
                <label className="field-label">Planning block<select value={selected} onChange={e => select(e.target.value)}>
                  {area.blocks.map(b => <option key={b.id}>{b.id}</option>)}</select></label>
                {block && <><div className="priority-box"><span>Investment priority</span><strong>{block.priority?.toFixed(1) ?? '—'}<small> / 100</small></strong>
                  <div className="track"><i style={{width: (block.priority ?? 0)+'%', background: priorityColor(block.priority)}}/></div></div>
                  <div className="measure"><span><ThermometerSun size={17}/> Surface heat</span><b>{block.lst_c?.toFixed(1) ?? '—'} °C</b></div>
                  <div className="measure"><span><Trees size={17}/> NDVI</span><b>{block.ndvi?.toFixed(2) ?? '—'}</b></div>
                  <div className="measure"><span><MapPin size={17}/> Area</span><b>{block.area_ha.toFixed(1)} ha</b></div>
                  {Object.entries(block.field_sources ?? {}).map(([field, source]) =>
                    <p className="source-note" key={field}>{field} · {source.source} · {source.updated_at}</p>)}
                  <div className="section-kicker indicator-heading">SCREENING INDICATORS</div>
                  {mapMetrics.filter(([, key]) => key !== 'priority').map(([label, key]) =>
                    <button className="measure metric-row" key={key} onClick={() => setLayer(label)}>
                      <span>{label}</span><b>{block[key]?.toFixed(1) ?? '—'}</b>
                    </button>)}
                  <button className="primary full" onClick={() => navigate('Investment lab')}>Open investment lab <ArrowRight size={16}/></button></>}
              </section>
            </div>
            <section className="card ranking"><div className="card-header"><div><div className="section-kicker">SCREENING RESULTS</div><h2>Priority blocks</h2></div><BarChart3 size={20}/></div>
              <div className="rank-list">{ranked.slice(0, 5).map((b, i) => <button key={b.id} onClick={() => select(b.id)}>
                <span className="rank-number">{String(i+1).padStart(2,'0')}</span><b>{b.id}</b><span className="rank-score">{b.priority?.toFixed(1)}</span><ChevronRight size={15}/></button>)}</div>
            </section>
          </>}
          {scenarioVisited && <div hidden={view !== 'Scenario analytics'}><ScenarioAnalytics area={area} selected={selected}
            active={view === 'Scenario analytics'} onSelect={select}
            onReview={inputs => { clearCopilot(); setCopilotScenario(inputs); navigate('AI copilot'); }}/></div>}
          {view === 'Investment lab' && <><div className="lab-grid">
            <section className="card form-card"><div className="section-kicker">SCENARIO INPUTS</div><h2>Budget allocation</h2>
              <label className="field-label">Available budget (PKR)<input type="number" min="0" max="10000000000" step="1000" value={budget}
                onChange={e => { allocationRequest.current += 1; setBusy(false);
                  setBudget(Math.max(0, Number(e.target.value))); setResult(null); }}/></label>
              <div className="field-label">Intervention packages</div>
              {interventionTypes.map(t => <label className="check-row" key={t}><input type="checkbox" checked={types.includes(t)} onChange={() => changeType(t)}/>{t}</label>)}
              <p className="muted">Package costs and benefits are planning assumptions. Allocation funds at most one package per block.</p>
              <button className="primary full" disabled={busy || !types.length || budget > 10000000000} onClick={runScenario}>{busy ? 'Optimizing…' : 'Optimize allocation'} <ArrowRight size={16}/></button>
            </section>
            <section className="card form-card"><div className="section-kicker">SCENARIO OUTPUT</div><h2>Allocation results</h2>
              {!result ? <div className="empty">Run an optimization to view funded blocks.</div> : <>
                <div className="result-summary"><div><small>Allocated</small><b>{money(result.spent)}</b></div><div><small>Remaining</small><b>{money(budget-result.spent)}</b></div></div>
                {result.allocations.length === 0 && <p>No packages fit this budget.</p>}
                <div className="table-wrap"><table><thead><tr><th>Block</th><th>Intervention</th><th>Units</th><th>Cost</th></tr></thead><tbody>
                  {result.allocations.map(a => <tr key={a.block_id}><td><button className="text-button" onClick={() => { select(a.block_id); navigate('Workspace'); }}>{a.block_id}</button></td>
                    <td>{a.intervention}</td><td>{a.units}</td><td>{money(a.cost)}</td></tr>)}</tbody></table></div></>}
            </section></div>
            {result && <section className="card ranking"><div className="card-header"><div><div className="section-kicker">ALLOCATION MAP</div><h2>Funded blocks</h2></div></div>
              <div className="map-wrap"><Suspense fallback={<div className="empty">Loading map…</div>}>
                <PlanningMap blocks={area.blocks} selected={selected} onSelect={id => { select(id); navigate('Workspace'); }} funded={funded} revision={area.metadata.revision}/>
              </Suspense></div><div className="map-foot"><i className="funded-key"/> Funded <i className="unfunded-key"/> Unfunded · Select a block to inspect</div>
            </section>}</>}
          {view === 'AI copilot' && <section className="card form-card copilot-card"><div className="section-kicker">PLANNING ASSISTANT</div><h2>Block assessment</h2>
            <label className="field-label">Planning block<select value={selected} onChange={e => select(e.target.value)}>
              {area.blocks.map(b => <option key={b.id}>{b.id}</option>)}</select></label>
            <div className="measure"><span><Droplets size={17}/> Evidence available</span><b>{block?.priority == null ? 'Incomplete' : 'Screening inputs'}</b></div>
            <p className="muted">The assistant receives the selected block’s indicators and dataset provenance. Review guidance before making decisions.</p>
            {copilotScenario && <div className="notice">Scenario inputs are included for this block.
              <button className="text-button" onClick={() => { setCopilotScenario(null); clearCopilot(); }}>Remove</button></div>}
            <label className="field-label">Planning question (optional)<textarea maxLength={1000} value={question}
              placeholder="What should we verify about water demand?" onChange={e => { setQuestion(e.target.value); clearCopilot(); }}/></label>
            <p className="muted">When Gemini is configured, the question, selected block indicators and scenario assumptions are sent to Google.</p>
            <button className="primary" onClick={askCopilot} disabled={copilotBusy || block?.priority == null}><Sparkles size={16}/>{copilotBusy ? 'Preparing…' : 'Generate assessment'}</button>
            {copilot && <div className="answer"><Check size={18}/><div>{copilot}</div></div>}
            {suggested && <button className="primary full" onClick={() => {
              setTypes([suggested]); setResult(null); navigate('Investment lab');
            }}>Explore {suggested.toLowerCase()} in investment lab <ArrowRight size={16}/></button>}
          </section>}
          {view === 'Settings' && <SourcesSettings blockIds={area.blocks.map(b => b.id)} onUpdated={refreshArea} onExplore={() => navigate('Workspace')}/>}
          <footer><span>SiteWise · Planning workspace</span><span>Need: 30% heat, 30% green, 20% water, 20% pressure · Priority: 75% need, 25% feasibility</span></footer>
        </>}
      </div>
    </main>
  </div>;
}
function mean(values: (number | null)[], suffix: string, digits = 1) {
  const valid = values.filter((x): x is number => x !== null);
  return valid.length ? (valid.reduce((a,b) => a+b, 0)/valid.length).toFixed(digits)+suffix : '—';
}
function Stat({icon, label, value, sub, tone = ''}: {icon: ReactNode; label: string; value: string; sub: string; tone?: string}) {
  return <div className="stat"><div className={'stat-icon '+tone}>{icon}</div><span>{label}</span><strong>{value}</strong><small>{sub}</small></div>;
}
createRoot(document.getElementById('root')!).render(<App/>);
