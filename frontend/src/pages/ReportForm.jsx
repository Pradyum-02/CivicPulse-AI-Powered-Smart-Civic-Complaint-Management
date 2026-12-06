import { useEffect, useState } from 'react';
import { Camera, CheckCircle2, ImagePlus, Send, Sparkles } from 'lucide-react';
import { post } from '../services/api';
import { Coordinates, Notice } from '../components';

export default function ReportForm({ catalog, onCreated, user, guest = false }) {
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
    finally { setBusy(''); }
  }
  async function submit(event) {
    event.preventDefault();
    if (!point || !file) { setError('Choose a location and upload an issue photo.'); return; }
    setError(''); setSuggestion(''); setBusy('submit');
    const data = new FormData(event.currentTarget);
    data.set('latitude', point.lat);
    data.set('longitude', point.lon);
    data.set('photo', file);
    try { onCreated(await post(guest ? '/guest/reports' : '/reports', data, { actor: user?.id })); }
    catch (err) { setError(err.message); setSuggestion(err.suggestedCategory || ''); }
    finally { setBusy(''); }
  }
  return <form className="report-form" onSubmit={submit}>
    <section className="card form-card">
      <h2>Contact details</h2>
      <p className="muted">Your name and mobile number stay private.</p>
      <div className="field-grid"><label>Full name<input name={guest ? 'name' : undefined} autoComplete="name"
        defaultValue={user?.name} readOnly={!guest} minLength={2} maxLength={100} required /></label>
        <label>Mobile number<input name={user?.phone ? undefined : 'phone'} type="tel" autoComplete="tel"
          defaultValue={user?.phone} readOnly={!!user?.phone} inputMode="tel" minLength={8} maxLength={30} required /></label></div>
    </section>
    <div className="split form-split">
      <section className="card form-card">
        <div className="section-icon"><Camera size={20} /></div><h2>Issue photo</h2>
        <p className="muted">Upload a clear photo of the issue. JPEG, PNG or WebP, up to 8 MB.</p>
        <label className="upload-zone">{preview ? <img src={preview} alt="Issue photo preview" /> : <><ImagePlus size={29} /><strong>Choose an issue photo</strong></>}
          <input type="file" aria-label="Issue photo" accept="image/jpeg,image/png,image/webp" required disabled={!!busy}
            onChange={(event) => { setFile(event.target.files[0] ?? null); setAnalysis(null); setError(''); setSuggestion(''); }} />
        </label>
        <button className="button secondary" type="button" disabled={!file || !!busy} onClick={analyze}>
          <Sparkles size={16} /> {busy === 'analysis' ? 'Analyzing…' : 'Suggest a category'}
        </button>
        {analysis && <div className="analysis-note" role="status"><Sparkles size={17} /><span>
          {analysis.decision === 'accepted' && categoryName(analysis.predicted_label)
            ? `Detected issue: ${categoryName(analysis.predicted_label)}` : analysis.explanation}
        </span></div>}
      </section>
      <section className="card form-card">
        <Coordinates point={point} coordinates={coordinates} onCoordinates={setCoordinates} />
        <label>Landmark or address (optional)<input name="address" placeholder="e.g. beside the park entrance" maxLength={250} /></label>
      </section>
    </div>
    <section className="card form-card report-fields">
      <h2>Issue details</h2><div className="field-grid">
        {!guest && <label>Complaint title (optional)<input name="title" placeholder="e.g. Waste blocking the footpath" maxLength={120} /></label>}
        <label>Category<select name="category" value={category} onChange={(event) => setCategory(event.target.value)} required>
          <option value="">Select a category</option>{catalog.categories.map((item) => <option key={item.id} value={item.code}>{item.name}</option>)}
        </select></label></div>
      <label>Description (optional)<textarea name="description" placeholder="Describe the issue and how to find it."
        maxLength={2500} rows={4} /></label>
      {categoryName(suggestion) && <button type="button" className="button secondary" onClick={() => {
        setCategory(suggestion); setSuggestion(''); setError('');
      }}>Use {categoryName(suggestion)}</button>}
      <Notice>{error}</Notice><div className="form-end"><span className="muted"><CheckCircle2 size={16} /> You’ll receive a tracking code after submission.</span>
        <button className="button primary" disabled={!!busy}>
          <Send size={16} />{busy === 'submit' ? 'Submitting…' : 'Submit complaint'}</button></div>
    </section>
  </form>;
}
