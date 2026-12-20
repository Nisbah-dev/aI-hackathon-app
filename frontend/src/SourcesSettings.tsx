import { useCallback, useEffect, useState } from 'react';
import { ArrowRight, Check, Database, Link2, RefreshCw, Upload } from 'lucide-react';
import { api, setAdminToken } from './api';

type Source = { id: string; name: string; kind: string; url: string | null; updated_at: string | null; error: string | null;
  interval_minutes: number; last_attempt: string | null };
type History = { name: string; timestamp: string; rows: number };
type Sources = { sources: Source[]; history: History[]; fields: string[]; authenticated_feeds_enabled: boolean };
type Format = 'csv' | 'geojson';

export function SourcesSettings({blockIds, onUpdated, onExplore}: {
  blockIds: string[]; onUpdated: () => Promise<void>; onExplore: () => void;
}) {
  const [data, setData] = useState<Sources | null>(null);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [admin, setAdmin] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [fileName, setFileName] = useState('');
  const [name, setName] = useState('');
  const [url, setUrl] = useState('');
  const [format, setFormat] = useState<Format>('geojson');
  const [token, setToken] = useState('');
  const [interval, setInterval] = useState(0);
  const [fileKey, setFileKey] = useState(0);
  const load = useCallback(async () => {
    try { setData(await api<Sources>('/api/sources')); setError(''); }
    catch (e) { setData(null); setError((e as Error).message); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const timer = window.setInterval(() => { void load(); }, 30000);
    return () => window.clearInterval(timer);
  }, [load]);

  async function action(work: () => Promise<void>) {
    setBusy(true); setError(''); setMessage('');
    try { await work(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  async function upload() {
    if (!file) return;
    const ext = file.name.toLowerCase().split('.').pop();
    if (ext !== 'csv' && ext !== 'geojson' && ext !== 'json') throw new Error('Choose a CSV or GeoJSON file.');
    if (file.size > 2_000_000) throw new Error('File exceeds the 2 MB limit.');
    const response = await api<{rows: number}>('/api/sources/import', {
      name: fileName.trim() || file.name, format: ext === 'csv' ? 'csv' : 'geojson', content: await file.text()
    });
    await onUpdated(); await load();
    setFile(null); setFileName(''); setFileKey(k => k+1);
    setMessage(`Imported ${response.rows} blocks. Scores and map have been refreshed.`);
  }
  async function connect() {
    await api('/api/sources/connect', { name: name.trim(), url: url.trim(), format, token: token || null, interval_minutes: interval });
    setName(''); setUrl(''); setToken('');
    await load(); setMessage('Connection saved. Select Sync now to fetch its data.');
  }
  async function sync(id: string) {
    const response = await api<{rows: number}>(`/api/sources/${id}/sync`, {});
    await onUpdated(); await load(); setMessage(`Synced ${response.rows} blocks. Scores and map have been refreshed.`);
  }
  async function disconnect(id: string) {
    await api(`/api/sources/${id}/disconnect`, {});
    await load(); setMessage('Connection removed. Previously imported values remain in the workspace.');
  }
  function example() {
    const csv = 'id,ndvi,lst_c,water_constraint,environmental_pressure,feasibility\n' +
      blockIds.slice(0, 3).map(id => `"${id.replaceAll('"', '""')}",0.4,35,50,50,70`).join('\n');
    const href = URL.createObjectURL(new Blob([csv], {type: 'text/csv'}));
    const link = document.createElement('a'); link.href = href; link.download = 'sitewise-example.csv'; link.click();
    URL.revokeObjectURL(href);
  }
  return <div className="sources-page">
    {error && <div role="alert" className="notice error">{error}</div>}
    {message && <div role="status" className="notice success"><Check size={17}/>{message}</div>}
    {!data && <section className="card form-card"><h2>Source access</h2>
      <label className="field-label">Administrator token, if configured
        <input type="password" autoComplete="off" value={admin} onChange={e => setAdmin(e.target.value)}/></label>
      <button className="primary" onClick={() => { setAdminToken(admin); void load(); }}>Open source settings</button>
    </section>}
    {data && <>
      <div className="lab-grid">
        <section className="card form-card"><div className="section-kicker">FILE IMPORT</div><h2><Upload size={21}/> Upload block data</h2>
          <p className="muted">Import CSV or GeoJSON attributes using existing block IDs. Partial updates are supported. Maximum 2 MB.</p>
          <label className="field-label">Source name<input value={fileName} maxLength={100} placeholder="DHA water survey" onChange={e => setFileName(e.target.value)}/></label>
          <label className="field-label">Data file<input key={fileKey} type="file" accept=".csv,.geojson,.json" onChange={e => setFile(e.target.files?.[0] ?? null)}/></label>
          <button className="primary full" disabled={!file || busy} onClick={() => void action(upload)}>Validate and import <ArrowRight size={16}/></button>
          <button className="text-button" onClick={example}>Download example CSV</button>
          <p className="muted">Fields · id, ndvi, lst_c, water_constraint, environmental_pressure, feasibility. Scores use 0–100.</p>
        </section>
        <section className="card form-card"><div className="section-kicker">HTTPS CONNECTION</div><h2><Link2 size={21}/> Connect a feed</h2>
          <p className="muted">Use a public HTTPS endpoint returning CSV or GeoJSON in the same block format. URL query parameters and private network addresses are unsupported.</p>
          <label className="field-label">Connection name<input value={name} maxLength={100} placeholder="DHA monitoring feed" onChange={e => setName(e.target.value)}/></label>
          <label className="field-label">Feed URL<input type="url" value={url} placeholder="https://data.example.org/blocks.geojson" onChange={e => setUrl(e.target.value)}/></label>
          <label className="field-label">Response format<select value={format} onChange={e => setFormat(e.target.value as Format)}><option value="geojson">GeoJSON</option><option value="csv">CSV</option></select></label>
          <label className="field-label">Refresh schedule<select value={interval} onChange={e => setInterval(Number(e.target.value))}>
            <option value={0}>Manual only</option><option value={5}>Every 5 minutes</option>
            <option value={15}>Every 15 minutes</option><option value={60}>Hourly</option><option value={1440}>Daily</option>
          </select></label>
          {data.authenticated_feeds_enabled && <label className="field-label">Bearer token, optional<input type="password" autoComplete="off" value={token} onChange={e => setToken(e.target.value)}/></label>}
          <button className="primary full" disabled={busy || !name.trim() || !url.trim()} onClick={() => void action(connect)}>Save connection <Link2 size={16}/></button>
        </section>
      </div>
      <section className="card form-card source-list"><div className="section-kicker">CONNECTED DATA</div><h2><Database size={21}/> Sources</h2>
        {!data.sources.length && <div className="empty">No sources added yet.</div>}
        {data.sources.map(s => <div className="source-row" key={s.id}><div><b>{s.name}</b><small>{s.url ?? 'File import'} · {s.kind.toUpperCase()}</small>
          <small>{s.updated_at ? 'Last update ' + s.updated_at : 'Not synced yet'}</small>
          {s.url && <small>{s.interval_minutes ? `Automatic · every ${s.interval_minutes} minutes` : 'Manual sync'}</small>}
          {s.error && <small className="source-error">{s.error}</small>}</div>
          {s.url && <div className="source-actions"><button className="outline-button" disabled={busy} onClick={() => void action(() => sync(s.id))}><RefreshCw size={15}/> Sync now</button>
            <button className="text-button" disabled={busy} onClick={() => void action(() => disconnect(s.id))}>Disconnect</button></div>}</div>)}
      </section>
      <section className="card form-card source-list"><div className="section-kicker">AUDIT HISTORY</div><h2>Recent updates</h2>
        {!data.history.length && <p className="muted">Successful imports and syncs will appear here.</p>}
        {data.history.map((h, i) => <div className="source-row" key={h.timestamp + h.name + i}><b>{h.name}</b><small>{h.rows} blocks · {h.timestamp}</small></div>)}
        <button className="primary full" onClick={onExplore}>View updated map <ArrowRight size={16}/></button>
      </section>
    </>}
  </div>;
}
