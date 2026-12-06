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
    if (!/^[A-Za-z0-9_-]{43}$/.test(privateKey)) { setError('Enter the private confirmation key saved at submission.'); return; }
    if (decision === 'reopen' && !note.trim()) { setError('Describe what still needs attention before reopening.'); return; }
    setBusy(true);
    const path = `/track/${result.tracking_code}`;
    try {
      if (decision === 'photos') {
        setEvidence(await post(path + '/evidence', { confirmation_key: privateKey }));
      } else {
        const outcome = await post(path + '/resolution', { confirmation_key: privateKey, decision, note });
        setResult((previous) => ({ ...previous, status: outcome.status }));
        setEvidence(null); setNote('');
        setMessage(decision === 'confirm' ? 'Resolution confirmed.' : 'Complaint reopened.');
        setResult(await api(path));
      }
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  const guest = result?.submission_type === 'guest';
  const reviewing = guest && result.status === 'pending_confirmation';
  const showReview = reviewing || (guest && result.status === 'resolved');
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
      <h3>Complaint timeline</h3>
      <ol className="timeline">{result.history.map((entry, idx) => <li key={`${entry.created_at}-${idx}`}>
        <strong>{statuses[entry.new_status]}</strong><small>{date(entry.created_at)}</small>
      </li>)}</ol>
      {showReview && <div className="guest-review">
        <h3>{reviewing ? 'Review and confirm the repair' : 'View repair evidence'}</h3>
        <label>Private confirmation key<input type="password" value={key} onChange={(event) => {
          setKey(event.target.value); setEvidence(null);
        }} maxLength={70} autoComplete="off" /></label>
        <button type="button" className="button secondary" disabled={busy} onClick={() => respond('photos')}>Review repair photos</button>
        {evidence && <div className="split photos">{Object.entries(evidence).map(([kind, url]) =>
          <div key={kind}><h3>{kind === 'before' ? 'Before' : 'After'}</h3>
            <a className="photo-link" href={url} target="_blank" rel="noreferrer">
              <img src={url} referrerPolicy="no-referrer" alt={kind === 'before' ? 'Original complaint photo' : 'Resolution photo'} />
            </a></div>)}</div>}
        {reviewing && <><label>Reason if reopening<textarea value={note} onChange={(event) => setNote(event.target.value)}
          maxLength={1000} rows={2} /></label>
          <div className="public-actions"><button type="button" className="button primary" disabled={busy}
            onClick={() => respond('confirm')}>Confirm resolution</button>
            <button type="button" className="button secondary" disabled={busy}
              onClick={() => respond('reopen')}>Reopen complaint</button></div></>}
      </div>}
    </div>}
  </section>;
}
