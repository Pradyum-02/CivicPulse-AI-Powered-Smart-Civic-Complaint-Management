import { useState } from 'react';
import { Radar } from 'lucide-react';
import { Notice, Status } from '../components';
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
  const Heading = compact ? 'h2' : 'h1';
  return <section className={`card tracking ${compact ? 'compact' : ''}`}>
    <div className="section-icon"><Radar size={22} /></div>
    <Heading>Track a complaint</Heading>
    <p className="muted">Enter your CivicPulse tracking number to see the current status.</p>
    <form onSubmit={track} className="track-form"><label className="sr-only" htmlFor="tracking">Tracking number</label>
      <input id="tracking" value={code} onChange={(event) => setCode(event.target.value)} placeholder="CP-…" required maxLength={43} />
      <button className="button primary" disabled={busy}>{busy && !result ? 'Checking…' : 'Track'}</button>
    </form>
    <Notice>{error}</Notice><Notice good>{message}</Notice>
    {result && <div className="public-track-result">
      <div className="section-head"><div><h2>{result.category}</h2>
        <p className="muted tracking-code">{result.tracking_code}</p></div><Status value={result.status} /></div>
      <div className="tracking-meta"><div><small>Department</small><strong>{result.department}</strong></div>
        <div><small>Submitted</small><strong>{date(result.created_at)}</strong></div>
        {result.resolved_at && <div><small>Resolved on</small><strong>{date(result.resolved_at)}</strong></div>}</div>
      {result.follows_duplicate && <p className="muted">This tracking number follows an existing complaint.</p>}
      <h3>Complaint timeline</h3>
      <ol className="timeline">{result.history.map((entry, idx) => <li key={`${entry.created_at}-${idx}`}>
        <strong>{statuses[entry.new_status]}</strong><small>{date(entry.created_at)}</small>
      </li>)}</ol>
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
