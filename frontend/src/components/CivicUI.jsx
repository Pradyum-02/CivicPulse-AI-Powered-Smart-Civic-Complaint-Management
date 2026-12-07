import { useEffect, useRef, useState } from 'react';
import { Check, ChevronRight, CircleAlert, ClipboardList, Flag, MapPin } from 'lucide-react';
import { apiUrl, date, statuses } from '../services/api';
import { Skeleton } from './Loading';

export function Park({ className = '' }) {
  return <img className={`park-art ${className}`} src="/city-park.webp" alt="" aria-hidden="true" />;
}

export function PageHero({ title, subtitle, Icon, back }) {
  return <header className="civic-hero">
    <div className="civic-hero-copy">
      <div className="hero-title">{back}<h1>{title}</h1></div>
      {subtitle && <p className="hero-badge">{Icon && <Icon size={19} />}<span>{subtitle}</span></p>}
    </div>
    <Park />
  </header>;
}

export function MobileNav({ links, current, onSelect }) {
  const selected = links.findIndex(({ id, href }) => current === (id ?? href));
  return <nav className="mobile-bottom" aria-label="Mobile navigation">
    <span className="mobile-highlight" aria-hidden="true" data-active={selected >= 0}>
      <span style={{ '--tab-index': Math.max(0, selected) }} />
    </span>
    {links.map(({ id, href, name, Icon }) => {
    const content = <><Icon size={22} /><span>{name}</span></>;
    return onSelect
      ? <button type="button" key={id} onClick={() => onSelect(id)} aria-current={current === id ? 'page' : undefined}>{content}</button>
      : <a key={href} href={href} aria-current={current === href ? 'page' : undefined}>{content}</a>;
  })}</nav>;
}

function CountUp({ value }) {
  const display = useRef(null);
  const previous = useRef(0);
  const formatted = value.toLocaleString();
  useEffect(() => {
    const from = previous.current;
    const node = display.current;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    let frame;
    const start = window.performance.now();
    function draw(now) {
      const progress = Math.min((now - start) / 220, 1);
      previous.current = reduced.matches ? value
        : Math.round(from + (value - from) * (1 - (1 - progress) ** 3));
      node.textContent = previous.current.toLocaleString();
      if (progress < 1 && !reduced.matches) frame = window.requestAnimationFrame(draw);
    }
    if (from !== value && !reduced.matches) draw(start);
    else {
      previous.current = value;
      node.textContent = formatted;
    }
    return () => window.cancelAnimationFrame(frame);
  }, [value, formatted]);
  return <span className="count-up">
    <span className="motion-sr-only">{formatted}</span>
    <span className="count-visual" data-value={formatted} aria-hidden="true"><span ref={display}>{formatted}</span></span>
  </span>;
}

export function SummaryStat({ label, value, loading, Icon = ClipboardList, tone = 'mint' }) {
  return <div className={`summary-stat tone-${tone}`}>
    <span className="summary-icon">{loading ? <Skeleton className="skeleton-stat-icon" /> : <Icon size={23} />}</span>
    <div><strong>{loading ? <Skeleton className="skeleton-stat-value" />
      : typeof value === 'number' ? <CountUp value={value} /> : value ?? '—'}</strong><span>{label}</span></div>
  </div>;
}

export function Priority({ value }) {
  if (!value) return null;
  const Icon = ['high', 'critical'].includes(value) ? CircleAlert : Flag;
  return <span className={`priority-chip priority-${value}`}><Icon size={13} />{value}</span>;
}

export function ReportThumbnail({ report, src, Icon = ClipboardList }) {
  const [failedSrc, setFailedSrc] = useState('');
  const url = src || (report?.before_media_id ? apiUrl(`/reports/${report.id}/media/${report.before_media_id}`) : '');
  return <span className="report-thumb"><Icon size={23} aria-hidden="true" />
    {url && failedSrc !== url && <img src={url} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer"
      onError={() => setFailedSrc(url)} />}</span>;
}

const timelineTitles = {
  submitted: 'Complaint Submitted', assigned: 'Assigned to Department', in_progress: 'Work in Progress',
  pending_approval: 'In Review', pending_confirmation: 'Awaiting Citizen Confirmation',
  resolved: 'Completed', reopened: 'Complaint Reopened',
};

export function ProgressTimeline({ entries, pending }) {
  return <ol className="civic-timeline">
    {entries.map((item, index) => {
      const current = index === entries.length - 1;
      return <li key={`${item.created_at}-${index}`} className={current ? 'current' : ''} aria-current={current ? 'step' : undefined}>
        <span className="timeline-dot">{!current && <Check size={13} />}</span>
        <div><strong>{timelineTitles[item.new_status] ?? statuses[item.new_status] ?? item.new_status}</strong>
          <small>{date(item.created_at)}{item.actor ? ` · ${item.actor}` : ''}</small>
          {item.note && <p>{item.note}</p>}</div>
      </li>;
    })}
    {pending && <li className="upcoming"><span className="timeline-dot" /><div><strong>Completed</strong><small>Pending citizen confirmation</small></div></li>}
  </ol>;
}

export function ReportLocation({ report }) {
  return <span className="report-location"><MapPin size={14} />{report.address || report.ward || 'Pinned location'}</span>;
}

export function SectionLink({ children, onClick }) {
  return <button type="button" className="text-button section-link" onClick={onClick}>{children}<ChevronRight size={16} /></button>;
}
