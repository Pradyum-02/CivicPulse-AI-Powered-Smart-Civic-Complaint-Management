import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Camera, Clock3, Copy, History, MapPin, Sparkles } from 'lucide-react';
import { pollVisible, updateIfChanged } from '../services/poll';
import { api, date, post, statuses } from '../services/api';
import { MapView, Notice, Photo, Status } from '../components';
import { ComplaintDetailSkeleton } from '../components/Loading';
import AdminReview from './AdminReview';

const actionLabels = {
  start: 'Start work', approve: 'Approve Resolution', return: 'Request Rework',
  reject: 'Reject complaint', confirm: 'Confirm resolution', reopen: 'Issue not resolved', cancel: 'Cancel complaint',
};

function actions(role, state) {
  if (role === 'worker' && ['assigned', 'reopened'].includes(state)) return ['start'];
  if (role === 'admin' && state === 'pending_approval') return ['approve', 'return'];
  if (role === 'admin' && ['submitted', 'assigned', 'reopened'].includes(state)) return ['reject'];
  if (role === 'citizen' && state === 'pending_confirmation') return ['confirm', 'reopen'];
  if (role === 'citizen' && ['submitted', 'assigned', 'reopened'].includes(state)) return ['cancel'];
  return [];
}

export default function ReportDetail({ id, user, onBack, onUpdate }) {
  const [report, setReport] = useState(null);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState('');
  const [rating, setRating] = useState('');
  const [worker, setWorker] = useState('');
  const [availability, setAvailability] = useState(null);
  const [proof, setProof] = useState(null);
  const [preview, setPreview] = useState('');
  const updating = useRef(false);
  const readVersion = useRef(0);
  const canAssign = report && !report.follows_duplicate && user.role === 'admin'
    && ['submitted', 'assigned', 'in_progress', 'reopened'].includes(report.status);
  const assignedWorker = report?.assigned_worker_id;

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    async function poll() {
      if (updating.current) return;
      const version = ++readVersion.current;
      try {
        const data = await api(`/reports/${id}`, { actor: user.id, signal: controller.signal });
        if (active && version === readVersion.current) updateIfChanged(setReport, data);
      } catch (err) {
        if (active && version === readVersion.current) {
          setError(err.message);
          if ([401, 404].includes(err.status)) setReport(null);
        }
      }
    }
    const stop = pollVisible(poll, 15000);
    return () => { active = false; controller.abort(); stop(); };
  }, [id, user.id]);
  useEffect(() => {
    if (!canAssign) return undefined;
    const controller = new AbortController();
    async function loadWorkers() {
      try {
        const result = await api(`/admin/reports/${id}/eligible?include_reason=true`,
          { signal: controller.signal, actor: user.id });
        if (!controller.signal.aborted) updateIfChanged(setAvailability, result);
      } catch (err) {
        if (!controller.signal.aborted) setAvailability({ workers: [], unavailable_reason: err.message });
      }
    }
    setAvailability(null);
    const stop = pollVisible(loadWorkers, 30000);
    return () => { controller.abort(); stop(); };
  }, [id, user.id, canAssign, assignedWorker]);
  useEffect(() => {
    if (!proof) { setPreview(''); return undefined; }
    const url = URL.createObjectURL(proof);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [proof]);

  async function run(path, body, success) {
    if (updating.current) return;
    updating.current = true;
    readVersion.current += 1;
    setBusy(true); setError(''); setMessage('');
    let saved = false;
    try {
      const result = await post(path, body, { actor: user.id });
      saved = true;
      setReport((current) => ({ ...current, status: result.status }));
      setNote(''); setRating(''); setWorker('');
      if (body instanceof FormData) setProof(null);
      setMessage(success); onUpdate();
      setReport(await api(`/reports/${id}`, { actor: user.id }));
    } catch (err) {
      setError(saved ? 'The change was saved. Refresh to see the latest complaint details.' : err.message);
    } finally {
      updating.current = false;
      setBusy(false);
    }
  }
  function runAction(action) {
    if (['approve', 'return', 'reject'].includes(action) && !note.trim()) {
      setError('Enter a reason before continuing.'); return;
    }
    run(`/reports/${id}/actions/${action}`, {
      note, rating: rating ? Number(rating) : null, review_id: report.review_id,
    }, action === 'confirm' ? 'Resolution confirmed.' : 'Complaint updated.');
  }
  function sendProof(event) {
    event.preventDefault();
    if (!proof) return;
    const body = new FormData();
    body.set('photo', proof); body.set('note', note);
    run(`/reports/${id}/proof`, body, 'Repair photo submitted. Waiting for citizen confirmation.');
  }
  async function copyCode() {
    try { await navigator.clipboard.writeText(report.tracking_code); setMessage('Tracking code copied.'); }
    catch { setError('Copy the tracking code from the complaint details.'); }
  }

  if (!report) return <div className="detail-stack">
    <button className="button secondary back" onClick={onBack}><ArrowLeft size={16} /> Back to complaints</button>
    {error ? <Notice>{error}</Notice> : <ComplaintDetailSkeleton admin={user.role === 'admin'} />}</div>;
  const permitted = report.follows_duplicate ? [] : actions(user.role, report.status);
  const submitting = user.role === 'worker' && report.status === 'in_progress';
  const eligible = availability?.workers ?? [];
  const selectedWorker = eligible.some((item) => item.id === worker) ? worker : '';
  const legacy = !report.follows_duplicate && user.role === 'admin' && report.status === 'pending_approval';
  const assessmentByType = Object.fromEntries([...report.assessments].reverse().map((item) => [item.assessment_type, item]));
  const before = report.media.find((media) => media.kind === 'before');
  const after = report.media.find((media) => media.kind === 'after');
  const point = { lat: report.latitude, lon: report.longitude };

  const actionFields = (permitted.length > 0 || submitting || canAssign || legacy) && <>
      {canAssign && <div className="field-grid assign"><label>Eligible workers
        <select value={selectedWorker} disabled={busy || !eligible.length}
          aria-describedby="worker-availability" onChange={(event) => setWorker(event.target.value)}>
          <option value="">{eligible.length ? 'Select a worker' : availability ? 'No eligible workers' : 'Checking availability…'}</option>
          {eligible.map((item) => <option key={item.id} value={item.id}>
            {item.name} · {item.department} · {item.workload}/{item.capacity} active</option>)}</select>
          <span id="worker-availability" className="muted" role="status">{availability?.unavailable_reason}</span>
        </label><button type="button" className="button primary" disabled={busy || !selectedWorker}
          onClick={() => run(`/admin/reports/${id}/assignment`, { worker_id: selectedWorker }, 'Worker assignment updated.')}>
          {report.assigned_worker_id ? 'Reassign worker' : 'Assign worker'} <ArrowRight size={16} /></button></div>}
      {(permitted.length > 0 || submitting) && <label>{submitting ? 'Resolution remarks (optional)' : 'Note or reason'}<textarea rows={2} value={note} maxLength={1000}
        onChange={(event) => setNote(event.target.value)} placeholder="Add a note for the complaint history" /></label>}
      {user.role === 'citizen' && report.status === 'pending_confirmation' && <label className="rating">Repair rating (optional)
        <select value={rating} onChange={(event) => setRating(event.target.value)}><option value="">Choose a rating</option>
          {[1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value} / 5</option>)}</select></label>}
      {submitting && <form onSubmit={sendProof} className="proof-form"><label>Resolution photo<input type="file" required
        accept="image/jpeg,image/png,image/webp" disabled={busy} onChange={(event) => setProof(event.target.files[0] || null)} /></label>
        {preview && <img className="proof-preview" src={preview} alt="Resolution photo preview" />}
        {busy && <label className="proof-progress">Uploading after-photo…<progress aria-label="Uploading after-photo" /></label>}
        <button className="button primary" disabled={busy || !proof}>{busy ? 'Submitting repair photo…' : 'Submit repair evidence'}</button></form>}
      {legacy && <button type="button" className="button secondary" disabled={busy}
        onClick={() => run(`/reports/${id}/reprocess-proof`, {}, 'Existing repair photo sent for citizen review.')}>Send existing photo for citizen review</button>}
      <div className="actions">{permitted.map((action) => <button key={action} type="button"
        className={`button ${['reopen', 'return', 'reject', 'cancel'].includes(action) ? 'secondary' : 'primary'}`}
        disabled={busy} onClick={() => runAction(action)}>{actionLabels[action]}</button>)}</div>
    </>;

  if (user.role === 'admin') return <AdminReview report={report} before={before} after={after}
    assessment={assessmentByType} actionFields={actionFields} onBack={onBack} copyCode={copyCode}
    error={error} message={message} />;

  return <div className="detail-stack">
    <button className="button secondary back" onClick={onBack}><ArrowLeft size={16} /> Back to complaints</button>
    <section className="card form-card">
      <div className="section-head"><div><span className="eyebrow">{report.category}</span><h1>{report.title}</h1></div><Status value={report.status} /></div>
      <p>{report.description}</p>
      {user.role === 'admin' && <span className="source-tag">{report.submission_type === 'guest' ? 'Guest' : 'Registered citizen'}</span>}
      {report.is_demo && <p className="demo-label">Demonstration record</p>}
      <div className="metadata"><div><small>Tracking code</small><strong className="tracking-code">{report.tracking_code}
        <button className="icon-button" aria-label="Copy tracking code" onClick={copyCode}><Copy size={15} /></button></strong></div>
        <div><small>Department</small><strong>{report.department}</strong></div>
        {!report.follows_duplicate && <div><small>Assigned worker</small><strong>{report.worker || 'Awaiting assignment'}</strong></div>}
        <div><small>Due date</small><strong><Clock3 size={14} /> {date(report.due_at)}</strong></div>
        <div><small>Priority</small><strong className={`priority ${report.priority}`}>{report.priority}</strong>
          {report.priority_reason && <small>{report.priority_reason}</small>}</div></div>
      {report.follows_duplicate
        ? <div className="analysis-note">This complaint follows an existing report. Its progress updates automatically.</div>
        : report.possible_duplicate && <div className="analysis-note">Possible duplicate flagged for review.</div>}
      <Notice>{error}</Notice><Notice good>{message}</Notice>
    </section>
    <div className="split">
      <section className="card form-card"><h2><Camera size={19} /> Photo evidence</h2>
        <div className="split photos"><div><h3>Before</h3><Photo key={before?.id} report={report} media={before} label="Original complaint photo" /></div>
          <div><h3>After</h3><Photo key={after?.id} report={report} media={after} label="Resolution photo" /></div></div>
      </section>
      <section className="card form-card"><h2><MapPin size={19} /> Location</h2>
        <p className="muted">{report.address || report.ward || 'Pinned location'} · {report.latitude.toFixed(5)}, {report.longitude.toFixed(5)}</p>
        <MapView point={point} />
      </section>
    </div>
    {actionFields && <section className="card form-card"><h2>{submitting ? 'Submit resolution proof' : 'Complaint actions'}</h2>{actionFields}</section>}
    <div className="split">
      <section className="card form-card"><h2><History size={19} /> Status timeline</h2>
        <ol className="timeline">{report.history.map((item, idx) => <li key={`${item.created_at}-${idx}`}>
          <strong>{statuses[item.new_status] || item.new_status}</strong>
          <small>{item.actor || 'CivicPulse'} · {date(item.created_at)}</small>{item.note && <p>{item.note}</p>}</li>)}</ol>
      </section>
      <section className="card form-card"><h2><Sparkles size={19} /> Assessments</h2>
        {assessmentByType.intake && <div className="assessment">
          <strong>{assessmentByType.intake.decision === 'accepted' ? 'Image check passed' : 'Original image check recorded'}</strong>
          {assessmentByType.intake.decision === 'accepted' && <p>Detected issue — {report.category}</p>}</div>}
        {assessmentByType.duplicate && <div className="assessment"><strong>Duplicate check</strong>
          <p>{report.follows_duplicate ? 'Linked to an existing complaint'
            : report.possible_duplicate ? 'Possible match flagged for review' : 'No existing matching complaint found'}</p></div>}
        {user.role === 'admin' && assessmentByType.resolution && <div className="assessment"><strong>Earlier repair photo assessment</strong>
          <p>{assessmentByType.resolution.explanation || 'Earlier repair evidence recorded.'}</p></div>}
        {!!report.feedback.length && <><h3>{report.submission_type === 'guest' ? 'Guest feedback' : 'Citizen feedback'}</h3>{report.feedback.map((item) => <div className="assessment" key={item.created_at}>
          <strong>{item.confirmed ? 'Repair confirmed' : 'Repair disputed'}{item.rating && ` · ${item.rating}/5`}</strong>
          {item.comment && <p>{item.comment}</p>}</div>)}</>}
        {!!report.assignments?.length && <><h3>Assignment history</h3>{report.assignments.map((item) => <div className="assessment" key={item.assigned_at}>
          <strong>{item.worker} · {item.method}</strong><small>{date(item.assigned_at)} – {item.ended_at ? date(item.ended_at) : 'Active'}</small></div>)}</>}
      </section>
    </div>
  </div>;
}
