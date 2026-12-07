import { useEffect, useRef, useState } from 'react';
import { Camera, ClipboardList, CloudUpload, FileText, Phone, Send, Sparkles, UserRound, X } from 'lucide-react';
import { post } from '../services/api';
import { Coordinates, Notice } from '../components';

export default function ReportForm({ catalog, onCreated, user, guest = false }) {
  const input = useRef(null);
  const pending = useRef(false);
  const [description, setDescription] = useState('');
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState('');
  const [analysis, setAnalysis] = useState(null);
  const [category, setCategory] = useState('');
  const [coordinates, setCoordinates] = useState({ lat: '', lon: '' });
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [suggestion, setSuggestion] = useState('');
  const categoryName = (code) => catalog.categories.find((item) => item.code === code)?.name;
  const lat = Number(coordinates.lat), lon = Number(coordinates.lon);
  const point = coordinates.lat && coordinates.lon && Math.abs(lat) <= 90 && Math.abs(lon) <= 180
    ? { lat, lon } : null;
  useEffect(() => {
    if (!file) { setPreview(''); return undefined; }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  async function analyze() {
    if (pending.current || !file) return;
    pending.current = true;
    setError(''); setSuggestion(''); setBusy('analysis');
    try {
      const body = new FormData();
      body.set('photo', file);
      const result = await post(guest ? '/guest/analysis' : '/analysis', body, { actor: user?.id });
      setAnalysis(result);
      if (result.decision === 'accepted' && categoryName(result.predicted_label)) {
        setCategory(result.predicted_label);
      }
    } catch (err) { setError(err.message); }
    finally { pending.current = false; setBusy(''); }
  }
  async function submit(event) {
    event.preventDefault();
    if (pending.current) return;
    if (!point || !file) { setError('Choose a location and upload an issue photo.'); return; }
    pending.current = true;
    setError(''); setSuggestion(''); setBusy('submit');
    const data = new FormData(event.currentTarget);
    data.set('latitude', point.lat);
    data.set('longitude', point.lon);
    data.set('photo', file);
    try { onCreated(await post(guest ? '/guest/reports' : '/reports', data, { actor: user?.id })); }
    catch (err) { setError(err.message); setSuggestion(err.suggestedCategory || ''); }
    finally { pending.current = false; setBusy(''); }
  }
  function selectFile(value) {
    setFile(value); setAnalysis(null); setError(''); setSuggestion('');
  }

  return <form className="report-form civic-report-form" onSubmit={submit}>
    <section className="card form-card civic-fields" aria-label="Report details">
      <label><span><UserRound size={19} /> Full Name</span><input name={guest ? 'name' : undefined} autoComplete="name"
        defaultValue={user?.name} readOnly={!guest} minLength={2} maxLength={100} required /></label>
      <label><span><Phone size={19} /> Mobile Number</span><input name={user?.phone ? undefined : 'phone'} type="tel" autoComplete="tel"
        defaultValue={user?.phone} readOnly={!!user?.phone} inputMode="tel" minLength={8} maxLength={30} required /></label>
      {!guest && <label><span><FileText size={19} /> Complaint title (optional)</span><input name="title" maxLength={120} /></label>}
      <label><span><ClipboardList size={19} /> Issue Category</span><select name="category" value={category}
        onChange={(event) => setCategory(event.target.value)} required>
        <option value="">Select a category</option>{catalog.categories.map((item) => <option key={item.id} value={item.code}>{item.name}</option>)}
      </select></label>
      <Coordinates point={point} coordinates={coordinates} onCoordinates={setCoordinates}
        address={guest ? <input aria-label="Landmark or address (optional)" name="address" placeholder="Street, intersection or landmark" maxLength={250} /> : undefined} />
      {!guest && <label>Landmark or address (optional)<input name="address" placeholder="Street, intersection or landmark" maxLength={250} /></label>}
      <label><span><FileText size={19} /> Description <em>(optional)</em></span>
        <textarea name="description" aria-label="Description (optional)" value={description} onChange={(event) => setDescription(event.target.value)}
          placeholder="Describe the issue and how to find it." maxLength={2500} rows={3} />
        <small className="character-count" aria-hidden="true">{description.length} / 2500</small>
      </label>
      {categoryName(suggestion) && <button type="button" className="button secondary" onClick={() => {
        setCategory(suggestion); setSuggestion(''); setError('');
      }}>Use {categoryName(suggestion)}</button>}
    </section>
    <section className="card form-card civic-upload">
      <h2><Camera size={22} /> Issue Photo</h2>
      <p className="muted">Add a clear photo of the issue. JPEG, PNG or WebP, up to 8 MB.</p>
      <div className="photo-picker">
        {preview && <div className="issue-preview"><img src={preview} alt="Issue photo preview" />
          <button type="button" className="icon-button" aria-label="Remove issue photo" disabled={!!busy} onClick={() => {
            input.current.value = ''; selectFile(null);
          }}><X size={17} /></button></div>}
        <label className="upload-zone"><CloudUpload size={26} /><strong>{preview ? 'Replace Photo' : 'Add Photo'}</strong><small>JPEG, PNG or WebP</small>
          <input ref={input} type="file" aria-label="Issue photo" accept="image/jpeg,image/png,image/webp" disabled={!!busy}
            onChange={(event) => selectFile(event.target.files[0] ?? null)} />
        </label>
      </div>
      {file && <button className="button secondary small" type="button" disabled={!!busy}
        aria-busy={busy === 'analysis'} onClick={analyze}>
        <Sparkles size={16} /> {busy === 'analysis' ? 'Validating photograph…' : 'Suggest a category'}
      </button>}
      {analysis && <div className="analysis-note" role="status"><Sparkles size={17} /><span>
        {analysis.decision === 'accepted' && categoryName(analysis.predicted_label)
          ? 'Detected issue: ' + categoryName(analysis.predicted_label) : analysis.explanation}
      </span></div>}
    </section>
    <Notice>{error}</Notice>
    <button className="button primary submit-report" disabled={!!busy} aria-busy={busy === 'submit'}><Send size={19} />
      {busy === 'submit' ? 'Submitting complaint…' : guest ? 'Submit Report' : 'Submit complaint'}</button>
    <span className="motion-sr-only" role="status">
      {busy === 'analysis' ? 'Validating photograph…' : busy === 'submit' ? 'Submitting complaint…' : ''}
    </span>
  </form>;
}
