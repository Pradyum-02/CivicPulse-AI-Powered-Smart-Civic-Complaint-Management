import { useState } from 'react';
import { Building2, CalendarDays, FileText, ImageOff, LockKeyhole, Search, Ticket, X } from 'lucide-react';
import { Notice, Status } from '../components';
import { PageHero, ProgressTimeline, ReportThumbnail } from '../components/CivicUI';
import { api, date, post, statuses } from '../services/api';

export default function Tracking({ compact = false, initialCode = '' }) {
  const [code, setCode] = useState(initialCode);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [key, setKey] = useState('');
  const [note, setNote] = useState('');
  const [evidence, setEvidence] = useState(null);
  async function track(event) {
    event.preventDefault();
    setBusy(true); setResult(null); setError(''); setMessage(''); setEvidence(null); setKey(''); setNote('');
    try { setResult(await api(`/track/${encodeURIComponent(code.trim().toUpperCase())}`)); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  async function respond(decision) {
    setError(''); setMessage('');
    const privateKey = key.trim();
    if (!/^(?:[A-Za-z0-9_-]{43}|[2-9A-HJ-NP-Z]{4}(?:-?[2-9A-HJ-NP-Z]{4}){3})$/i.test(privateKey)) {
      setError('Enter the private confirmation key saved at submission.'); return;
    }
    setBusy(true);
    const path = `/track/${result.tracking_code}`;
    try {
      if (decision === 'photos') {
        setEvidence(await post(path + '/evidence', { confirmation_key: privateKey }));
      } else {
        const outcome = await post(path + '/resolution', {
          confirmation_key: privateKey, decision, note, review_id: evidence.review_id,
        });
        setResult((previous) => ({ ...previous, status: outcome.status }));
        setEvidence(null); setNote('');
        setMessage(decision === 'confirm' ? 'Resolution confirmed.' : 'Complaint reopened.');
        setResult(await api(path));
      }
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  const guest = result?.submission_type === 'guest';
  const reviewing = guest && !result.follows_duplicate && result.status === 'pending_confirmation';
  return <section className={`tracking civic-tracking ${compact ? 'compact' : ''}`}>
    {compact ? <h2>Track Complaint</h2>
      : <PageHero title="Track Complaint" subtitle="Check the status of your complaint" Icon={Search} />}
    <form onSubmit={track} className="track-form">
      <div className="tracking-input"><Ticket size={25} /><label htmlFor="tracking">Enter Tracking ID
        <input id="tracking" aria-label="Tracking number" value={code} onChange={(event) => setCode(event.target.value)} placeholder="CP-…" required maxLength={43} /></label>
        {code && <button type="button" className="icon-button" aria-label="Clear tracking number" onClick={() => setCode('')}><X size={20} /></button>}</div>
      <button className="button primary" disabled={busy}><Search size={19} />{busy && !result ? 'Checking…' : 'Track Now'}</button>
    </form>
    <Notice>{error}</Notice><Notice good>{message}</Notice>
    {result && <div className="card public-track-result">
      <div className="tracking-summary"><ReportThumbnail src={evidence?.before} Icon={guest ? LockKeyhole : ImageOff} />
        <div><div className="section-head"><h2>{result.category}</h2><Status value={result.status} /></div>
          <p className="muted tracking-code"><FileText size={14} /> {result.tracking_code}</p>
      <div className="tracking-meta"><div><small><CalendarDays size={15} /> Submitted Date</small><strong>{date(result.created_at)}</strong></div>
        <div><small><Building2 size={15} /> Assigned Department</small><strong>{result.department}</strong></div>
        {result.resolved_at && <div><small>Resolved on</small><strong>{date(result.resolved_at)}</strong></div>}</div></div></div>
      {result.follows_duplicate && <p className="muted">This tracking number follows an existing complaint.</p>}
      <h3>Complaint Progress</h3>
      <ProgressTimeline entries={result.history} pending={!['resolved', 'rejected', 'cancelled'].includes(result.status)} />
      <div className="tracking-evidence-summary"><div><h3>Before Photo</h3>
        <ReportThumbnail src={evidence?.before} Icon={guest ? LockKeyhole : ImageOff} /></div>
        <div><h3>Status Note</h3><div className="analysis-note">
          {result.status === 'pending_confirmation' ? 'Repair evidence is ready for the reporter to review.'
            : result.status === 'in_progress' ? 'Work on this complaint is in progress.'
              : `Current status · ${statuses[result.status]}`}
        </div></div></div>
      {guest && <div className="guest-review">
        <h3>{reviewing ? 'Review and confirm the repair' : 'View complaint photos'}</h3>
        <label>Private confirmation key<input type="password" value={key} onChange={(event) => {
          setKey(event.target.value); setEvidence(null);
        }} maxLength={70} autoComplete="off" /></label>
        <button type="button" className="button secondary" disabled={busy} onClick={() => respond('photos')}>View photos</button>
        {evidence && <div className="split photos">{['before', 'after'].filter((kind) => evidence[kind]).map((kind) =>
          <div key={kind}><h3>{kind === 'before' ? 'Before' : 'After'}</h3>
            <a className="photo-link" href={evidence[kind]} target="_blank" rel="noreferrer">
              <img src={evidence[kind]} referrerPolicy="no-referrer" alt={kind === 'before' ? 'Original complaint photo' : 'Resolution photo'} />
            </a></div>)}</div>}
        {reviewing && evidence?.after && <><label>Reason if reopening (optional)<textarea value={note} onChange={(event) => setNote(event.target.value)}
          maxLength={1000} rows={2} /></label>
          <div className="public-actions"><button type="button" className="button primary" disabled={busy}
            onClick={() => respond('confirm')}>Confirm resolution</button>
            <button type="button" className="button secondary" disabled={busy}
              onClick={() => respond('reopen')}>Issue not resolved</button></div></>}
      </div>}
    </div>}
  </section>;
}
