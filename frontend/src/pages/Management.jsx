import { useEffect, useState } from 'react';
import { Building2, ClipboardCheck, Pencil, Plus, X } from 'lucide-react';
import { api, date, post, readable } from '../services/api';
import { Empty, Loading, Notice } from '../components';

const departmentForm = { code: '', name: '', active: true };
const workerForm = { name: '', login_id: '', department_id: '', ward_id: '', password: '', capacity: 5, is_demo: false, active: true };
const choices = ['segregated', 'partly_segregated', 'mixed', 'no_waste', 'locked'];

export function Management({ mode, workers, catalog, onUpdate }) {
  const departments = mode === 'departments';
  const blank = departments ? departmentForm : workerForm;
  const [item, setItem] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const entries = departments ? catalog.departments : workers;
  const title = departments ? 'department' : 'worker';

  function edit(entry) {
    setError(''); setNotice('');
    setItem({ ...Object.fromEntries(Object.entries(blank).map(([key, value]) => [key, entry?.[key] ?? value])),
      id: entry?.id });
  }
  async function save(event) {
    event.preventDefault(); setBusy(true); setNotice(''); setError('');
    const { id, ...body } = item;
    if (!departments) {
      body.ward_id ||= null;
      body.password ||= null;
    }
    try {
      await api(`/admin/${mode}${id ? `/${id}` : ''}`, { method: id ? 'PUT' : 'POST', body });
      setItem(null); setNotice(departments ? 'Department saved.' : 'Worker saved.');
      await onUpdate();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  function change(event) {
    const { name, value, checked, type } = event.target;
    setItem((previous) => ({ ...previous, [name]: type === 'checkbox' ? checked : type === 'number' ? Number(value) : value }));
  }
  return <div className="detail-stack"><section className="card form-card">
    <div className="section-head"><div><h2>{departments ? 'Department directory' : 'Worker directory'}</h2>
      <p className="muted">Manage {departments ? 'the departments that receive complaints.' : 'credentials, jurisdictions and assignment capacity.'}</p></div>
      <button className="button primary" onClick={() => edit(null)}><Plus size={17} /> Add {title}</button></div>
    <Notice>{error}</Notice><Notice good>{notice}</Notice>
    <div className="directory">{entries.map((entry) => <div key={entry.id} className="directory-row">
      <span className="section-icon"><Building2 size={19} /></span><div><strong>{entry.name}</strong>
        <small>{departments ? entry.code : [entry.login_id, entry.department, entry.ward, `${entry.workload}/${entry.capacity} active`].filter(Boolean).join(' · ')}</small></div>
      <span className={`status ${entry.active ? 'status-resolved' : 'status-cancelled'}`}><i />{entry.active ? 'Active' : 'Inactive'}</span>
      <button className="icon-button" aria-label={`Edit ${entry.name}`} onClick={() => edit(entry)}><Pencil size={17} /></button></div>)}</div>
    {!entries.length && <Empty title="No entries yet" message={`Add a ${title} to begin.`} />}
  </section>
  {item && <form onSubmit={save} className="card form-card"><div className="section-head"><h2>{item.id ? 'Edit' : 'Add'} {title}</h2>
    <button className="icon-button" type="button" aria-label="Close editor" onClick={() => setItem(null)}><X size={20} /></button></div>
    <div className="field-grid"><label>Name<input name="name" value={item.name} onChange={change} minLength={2} maxLength={100} required /></label>
    {departments ? <label>Department code<input name="code" value={item.code} onChange={change} pattern="[a-z][a-z0-9_]{1,29}" required /></label> : <>
      <label>Login ID<input name="login_id" value={item.login_id} onChange={change} minLength={3} maxLength={64} required /></label>
      <label>Password {item.id && '(leave blank to keep it)'}<input type="password" name="password" autoComplete="new-password"
        value={item.password} onChange={change} minLength={10} maxLength={128} required={!item.id} /></label>
      <label>Department<select name="department_id" value={item.department_id} onChange={change} required>
        <option value="">Select department</option>{catalog.departments.filter((entry) => entry.active).map((entry) => <option key={entry.id} value={entry.id}>{entry.name}</option>)}</select></label>
      <label>Jurisdiction<select name="ward_id" value={item.ward_id} onChange={change}>
        <option value="">Outside mapped wards</option>{catalog.wards.filter((entry) => entry.code.startsWith('DEMO-') === item.is_demo)
          .map((entry) => <option key={entry.id} value={entry.id}>{entry.name}</option>)}</select></label>
      <label>Assignment capacity<input name="capacity" type="number" min="1" max="100" value={item.capacity} onChange={change} required /></label></>}</div>
    <label className="checkbox"><input type="checkbox" name="active" checked={item.active} onChange={change} /> Active</label>
    {!departments && <label className="checkbox"><input type="checkbox" name="is_demo" checked={item.is_demo}
      onChange={(event) => setItem({ ...item, is_demo: event.target.checked, ward_id: '' })} /> Demonstration worker</label>}
    <Notice>{error}</Notice><button className="button primary" disabled={busy}>{busy ? 'Saving…' : 'Save changes'}</button>
  </form>}</div>;
}

export function WasteRound() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => { api('/waste').then(setData).catch((err) => setError(err.message)); }, []);
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('');
    const form = event.currentTarget;
    try {
      await post('/waste', Object.fromEntries(new FormData(form)));
      form.reset(); setData(await api('/waste')); setNotice('Collection recorded.');
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  if (!data) return error ? <Notice>{error}</Notice> : <Loading />;
  return <div className="split"><form className="card form-card" onSubmit={submit}>
    <h2><ClipboardCheck size={20} /> Log a collection</h2>
    <label>Household<select name="household_id" required><option value="">Select household</option>
      {data.households.map((item) => <option key={item.id} value={item.id}>{item.household_code} · {item.address}</option>)}</select></label>
    <label>Segregation status<select name="segregation_status" required><option value="">Choose a status</option>
      {choices.map((item) => <option key={item} value={item}>{readable(item)}</option>)}</select></label>
    <label>Note (optional)<textarea name="note" maxLength={500} rows={3} /></label>
    <Notice>{error}</Notice><Notice good>{notice}</Notice><button className="button primary" disabled={busy || !data.households.length}>
      {busy ? 'Saving…' : 'Save collection'}</button></form>
    <section className="card form-card"><h2>Collection history</h2>{data.history.map((item, index) => <div className="assessment" key={`${item.collected_at}-${index}`}>
      <strong>{item.household_code} · {readable(item.segregation_status)}</strong><small>{date(item.collected_at)}</small>
      {item.note && <p>{item.note}</p>}</div>)}
      {!data.history.length && <Empty title="No collections yet" message="Saved rounds will appear here." />}</section></div>;
}

export function WasteGuide() {
  const streams = [
    ['Wet waste', 'Food scraps, fruit peels and garden clippings.'],
    ['Dry waste', 'Clean paper, cardboard, glass, plastic and metal.'],
    ['Sanitary waste', 'Wrap diapers and used sanitary products securely before disposal.'],
    ['Special care waste', 'Keep batteries, chemicals and sharp objects separate. Follow local disposal instructions.'],
  ];
  return <div className="split">{streams.map(([name, description]) => <section key={name} className="card form-card">
    <h2>{name}</h2><p>{description}</p></section>)}</div>;
}
