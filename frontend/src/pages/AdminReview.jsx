import { useState } from 'react';
import { ArrowRight, Building2, CalendarDays, Camera, ChevronRight, ClipboardList, Clock3, Copy,
  FileText, Flag, Home, Info, MapPin, MessageSquare, Sparkles, Tag, UserRound, Zap } from 'lucide-react';
import { MapView, Notice, Photo, Status } from '../components';
import { Priority, ProgressTimeline } from '../components/CivicUI';
import { date } from '../services/api';

function Card({ title, Icon, children, tag, extra = '' }) {
  return <section className={`card review-card ${extra}`}><header>
    <h2><Icon size={22} /> {title}</h2>{tag}
  </header><div className="review-card-content">{children}</div></section>;
}

export default function AdminReview({ report, before, after, assessment, actionFields, onBack, copyCode, error, message }) {
  const [tab, setTab] = useState('review');
  const intake = assessment.intake;
  const historical = assessment.resolution;
  const rows = [
    [MapPin, 'Location', report.address || report.ward || `${report.latitude.toFixed(5)}, ${report.longitude.toFixed(5)}`],
    [CalendarDays, 'Submitted', date(report.created_at)], [Building2, 'Department', report.department],
    [Tag, 'Category', <span key="category" className="code-chip">{report.category}</span>],
    [FileText, 'Description', report.description || 'No description provided.'],
  ];
  return <article className="admin-review">
    <nav className="review-crumbs" aria-label="Breadcrumb">
      <a href="#overview" aria-label="Dashboard"><Home size={16} /></a><ChevronRight size={14} />
      <button type="button" className="text-button" onClick={onBack}>Complaints</button><ChevronRight size={14} />
      {report.status === 'pending_approval' && <><a href="#review">Review Queue</a><ChevronRight size={14} /></>}
      <span>{report.tracking_code}</span>
    </nav>
    <div className="section-head review-title"><div><h1>{report.title}</h1>
      <p className="tracking-code">Tracking ID: {report.tracking_code}<button className="icon-button" aria-label="Copy tracking code" onClick={copyCode}><Copy size={16} /></button></p>
    </div><Status value={report.status} label={report.status === 'pending_approval' ? 'In Review' : undefined} /></div>
    <div className="review-tabs" aria-label="Complaint details views">
      <button type="button" aria-pressed={tab === 'review'} onClick={() => setTab('review')}><ClipboardList size={18} /> Review Details</button>
      <button type="button" aria-pressed={tab === 'activity'} onClick={() => setTab('activity')}><MessageSquare size={18} /> Activity &amp; Notes</button>
    </div>
    <Notice>{error}</Notice><Notice good>{message}</Notice>
    <div className="review-columns">
      <div key={tab} className="review-stack review-tab-content">
      {tab === 'review' ? <>
        <Card title="Complaint Information" Icon={ClipboardList}
          tag={<span className="code-chip"><UserRound size={14} />{report.submission_type === 'guest' ? 'Submitted by Guest' : 'Submitted by Citizen'}</span>}>
          <div className="complaint-information">
            <Photo report={report} media={before} label="Complaint overview photo" />
            <dl>{rows.map(([Icon, label, value]) => <div key={label}><dt><Icon size={16} /> {label}</dt><dd>{value}</dd></div>)}</dl>
          </div>
        </Card>
        <Card title="AI Assessment Summary" Icon={Sparkles} tag={intake && <span className="code-chip">AI Intake</span>}>
          <div className="review-assessment-grid">
            <div className="review-assessment mint"><strong><ClipboardList size={18} /> Original Photo</strong>
              <p>{intake?.decision === 'accepted' ? 'Image check passed' : intake ? 'Original image check recorded' : 'No intake assessment recorded'}</p></div>
            <div className="review-assessment mint"><strong><Camera size={18} /> Resolution Evidence</strong>
              <p>{report.status === 'resolved' ? 'The reporter confirmed the repair.' : after ? 'Repair photograph submitted for review.' : 'Awaiting a repair photograph.'}</p>
              {historical && <details><summary>Earlier assessment</summary><p>{historical.explanation || 'An earlier repair assessment was recorded.'}</p></details>}</div>
          </div>
          <div className="review-assessment cream"><div className="section-head"><strong><Flag size={18} /> Priority Reason</strong><Priority value={report.priority} /></div>
            <p>{report.priority_reason || 'No priority note recorded.'}</p></div>
        </Card>
        <Card title="Photo Comparison" Icon={Camera}><div className="photo-compare">
          {[['Before (Submitted)', before, 'Original complaint photo'], ['After (Resolution)', after, 'Resolution photo']]
            .map(([title, media, label]) => <figure key={title}><div className="comparison-image">
              <Photo key={media?.id} report={report} media={media} label={label} /><figcaption>{title}</figcaption></div>
              {media?.created_at && <small><CalendarDays size={14} /> {date(media.created_at)}</small>}
            </figure>)}
          <span className="comparison-arrow" aria-hidden="true"><ArrowRight size={19} /></span>
        </div></Card>
      </> : <>
        <Card title="Activity & Notes" Icon={MessageSquare}>
          {!!report.feedback.length && <><h3>Reporter feedback</h3>{report.feedback.map((item) => <div className="assessment" key={item.created_at}>
            <strong>{item.confirmed ? 'Repair confirmed' : 'Repair disputed'}{item.rating ? ` · ${item.rating}/5` : ''}</strong>
            {item.comment && <p>{item.comment}</p>}</div>)}</>}
          <h3>Assignment history</h3>
          {report.assignments?.length ? report.assignments.map((item) => <div className="assessment" key={item.assigned_at}>
            <strong>{item.worker} · {item.method}</strong><small>{date(item.assigned_at)} – {item.ended_at ? date(item.ended_at) : 'Active'}</small>
          </div>) : <p className="muted">No assignment recorded.</p>}
        </Card>
        <Card title="Location" Icon={MapPin}><MapView point={{ lat: report.latitude, lon: report.longitude }} /></Card>
      </>}
      </div>
      <aside className="review-stack">
        <Card title="Status Timeline" Icon={Clock3}><ProgressTimeline entries={[...report.history].reverse()}
          pending={!['resolved', 'cancelled', 'rejected'].includes(report.status)} /></Card>
        <Card title="Review Actions" Icon={Zap} extra="review-actions">
          {actionFields}
          <div className="analysis-note"><Info size={18} /><span>
            {report.status === 'pending_approval' ? 'Send the saved evidence to the reporter for confirmation, or request rework with a note.'
              : report.status === 'pending_confirmation' ? 'The reporter can review both photographs and confirm the repair or reopen the complaint.'
                : report.assigned_worker_id ? `Assigned to ${report.worker || 'a worker'}.` : 'Awaiting assignment.'}
          </span></div>
        </Card>
      </aside>
    </div>
  </article>;
}

