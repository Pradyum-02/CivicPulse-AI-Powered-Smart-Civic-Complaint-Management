import { useState } from 'react';
import { Activity, AlertTriangle, ArrowRight, Bell, Building2, CalendarDays, ChartNoAxesCombined, CheckCircle2,
  ChevronLeft, ChevronRight, ClipboardList, Clock3, CloudUpload, Filter, History, List, MapPin, Play, Plus, RefreshCw, Search, Ticket, UserRound, Wrench } from 'lucide-react';
import { Empty, Loading, MapView, Status } from '../components';
import { PageHero, Priority, ReportLocation, ReportThumbnail, SectionLink, SummaryStat } from '../components/CivicUI';
import { ComplaintListSkeleton } from '../components/Loading';
import { date, readable, statuses } from '../services/api';

const terminal = ['resolved', 'cancelled', 'rejected'];
export const historyStatuses = [...terminal, 'pending_approval', 'pending_confirmation'];
export const canStart = (report) => ['assigned', 'reopened'].includes(report.status);
const pageSize = 12;

function TaskAction({ item, onStart, openReport, busy }) {
  if (canStart(item)) return <button className="button primary small" type="button"
    disabled={busy === item.id} onClick={() => onStart(item)}><Play size={14} />{busy === item.id ? 'Starting…' : 'Start Work'}</button>;
  if (item.status === 'in_progress') return <button className="button secondary small" type="button"
    onClick={() => openReport(item.id)}><CloudUpload size={15} /> Upload Proof</button>;
  return <button className="button secondary small" type="button" onClick={() => openReport(item.id)}>
    <History size={15} /> {item.status.startsWith('pending') ? 'View Proof' : 'History'}</button>;
}

export function ReportRows({ items, openReport, worker = false, admin = false, loading, onStart, busy, selection, onToggle }) {
  if (loading) return <ComplaintListSkeleton table={worker || admin} worker={worker} admin={admin} selection={selection} />;
  if (!items.length) return <Empty title="No complaints found" message="Complaints that match this view will appear here." />;
  return <>
    {(worker || admin) && <div className="data-table-wrap">
      <table className="data-table">
        <thead><tr>
          {selection && <th scope="col"><input type="checkbox" aria-label="Select tasks on this page"
            checked={items.every((item) => selection.has(item.id))}
            onChange={(event) => onToggle(items.map((item) => item.id), event.target.checked)} /></th>}
          {admin && <th scope="col">ID</th>}
          <th scope="col">{worker ? 'Task / Location' : 'Complaint'}</th>
          {admin && <th scope="col">Location</th>}
          {worker && <th scope="col">Priority</th>}
          <th scope="col">Status</th>
          {admin && <th scope="col">Assigned Worker</th>}
          <th scope="col">{worker ? 'Due Time' : 'Reported'}</th>
          {worker && <th scope="col">Actions</th>}
        </tr></thead>
        <tbody>{items.map((item) => <tr key={item.id}>
          {selection && <td><input type="checkbox" aria-label={`Select ${item.title}`}
            checked={selection.has(item.id)} onChange={(event) => onToggle([item.id], event.target.checked)} /></td>}
          {admin && <td className="table-code">{item.tracking_code}</td>}
          <td><button type="button" className="table-complaint" onClick={() => openReport(item.id)}>
            <ReportThumbnail report={item} /><span><strong>{item.title}</strong>
            {worker ? <ReportLocation report={item} /> : <small>{item.category}</small>}</span>
          </button></td>
          {admin && <td><ReportLocation report={item} /></td>}
          {worker && <td><Priority value={item.priority} /></td>}
          <td><span className="table-chips">{admin && <Priority value={item.priority} />}<Status value={item.status} /></span></td>
          {admin && <td><span className="table-worker">{item.worker && <span className="tiny-avatar">{item.worker[0]}</span>}{item.worker || 'Unassigned'}</span></td>}
          <td className="table-date"><CalendarDays size={14} /> {date(worker ? item.due_at : item.created_at)}</td>
          {worker && <td><div className="table-actions"><TaskAction item={item} onStart={onStart} openReport={openReport} busy={busy} />
            <button type="button" className="button secondary small" onClick={() => openReport(item.id)}>View Details</button>
          </div></td>}
        </tr>)}</tbody>
      </table>
    </div>}
    <div className={`report-cards ${worker || admin ? 'tablet-cards' : ''}`} role="list">
      {items.map((item) => <article className={`card mini-report ${worker ? 'task-card' : ''}`} role="listitem" key={item.id}>
        <button type="button" className="mini-report-link" onClick={() => openReport(item.id)}>
          <ReportThumbnail report={item} />
          <span className="mini-report-info"><strong>{item.title}</strong><ReportLocation report={item} />
            <small><CalendarDays size={13} /> {worker ? 'Due ' : ''}{date(worker ? item.due_at : item.created_at)}</small>
            {!worker && <span className="code-chip"><Ticket size={12} />{item.tracking_code}</span>}
          </span>
          <span className="mini-chips"><Priority value={item.priority} /><Status value={item.status} /></span>
          {!worker && <ChevronRight className="mini-chevron" size={17} />}
        </button>
        {worker && <div className="task-card-actions"><TaskAction item={item} onStart={onStart} openReport={openReport} busy={busy} />
          <button type="button" className="button secondary small" onClick={() => openReport(item.id)}><ArrowRight size={15} /> View Details</button>
          {item.status === 'pending_confirmation' && <p><CheckCircle2 size={15} /> Awaiting citizen confirmation</p>}
        </div>}
      </article>)}
    </div>
  </>;
}

const sortItems = (items, mode) => [...items].sort((a, b) => mode === 'due'
  ? new Date(a.due_at) - new Date(b.due_at) : new Date(b.created_at) - new Date(a.created_at));

export function WorkspaceMap({ items, openReport }) {
  const [selection, setSelection] = useState('');
  const located = items.filter((item) => item.latitude != null && item.longitude != null);
  const chosen = located.find((item) => item.id === selection) || located[0];
  if (!chosen) return <Empty title="No complaint locations" message="Locations will appear here as complaints are added." />;
  return <section className="card form-card workspace-map">
    <label>Complaint location<select value={chosen.id} onChange={(event) => setSelection(event.target.value)}>
      {located.map((r) => <option key={r.id} value={r.id}>{r.title} · {r.tracking_code}</option>)}
    </select></label>
    <MapView point={{ lat: chosen.latitude, lon: chosen.longitude }} />
    <button type="button" className="button secondary" onClick={() => openReport(chosen.id)}>View Details <ArrowRight size={16} /></button>
  </section>;
}

export function TaskBoard({ items, openReport, loading, onStart, busy, mode = 'overview', initialQuery = '' }) {
  const [query, setQuery] = useState(initialQuery);
  const [priority, setPriority] = useState('');
  const [status, setStatus] = useState('');
  const [ward, setWard] = useState('');
  const [due, setDue] = useState('');
  const [sort, setSort] = useState('due');
  const [view, setView] = useState('list');
  const [page, setPage] = useState(1);
  const [selection, setSelection] = useState(() => new Set());
  const today = new Date();
  const endOfDay = new Date(today.getFullYear(), today.getMonth(), today.getDate() + 1).getTime();
  const dates = {
    today: (timestamp) => timestamp >= endOfDay - DAY && timestamp < endOfDay,
    week: (timestamp) => timestamp >= today.getTime() && timestamp < endOfDay + 6 * DAY,
    overdue: (timestamp, state) => timestamp < today.getTime() && !terminal.includes(state),
  };
  const areas = [...new Set(items.map((item) => item.ward).filter(Boolean))].sort();
  const filtered = sortItems(items.filter((item) => (
    (!priority || item.priority === priority) && (!status || item.status === status) &&
    (!due || (item.due_at && dates[due](new Date(item.due_at).getTime(), item.status))) &&
    (!ward || item.ward === ward) && [item.title, item.address, item.tracking_code].some(
      (value) => value?.toLowerCase().includes(query.trim().toLowerCase()))
  )), sort);
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const activePage = Math.min(page, pages);
  const sliced = filtered.slice((activePage - 1) * pageSize, activePage * pageSize);
  const change = (setter) => (event) => { setter(event.target.value); setPage(1); };
  const selected = filtered.filter((item) => selection.has(item.id));
  function toggleSelection(ids, include) {
    setSelection((previous) => {
      const updated = new Set(previous);
      for (const id of ids) {
        if (include) updated.add(id);
        else updated.delete(id);
      }
      return updated;
    });
  }
  return <section className="task-board">
    <div className="section-head board-heading"><h2>{mode === 'history' ? 'Task History' : mode === 'proof' ? 'Upload Proof' : 'Assigned Tasks'}{!loading && ` (${filtered.length})`}</h2>
      <div className="board-controls">
        <div className="segmented" aria-label="Task view"><button type="button" aria-label="List view" aria-pressed={view === 'list'} onClick={() => setView('list')}><List size={17} /></button>
          <button type="button" aria-label="Map view" aria-pressed={view === 'map'} onClick={() => setView('map')}><MapPin size={17} /></button></div>
        <select aria-label="Sort tasks" value={sort} onChange={change(setSort)}><option value="due">Sort: Due Soon</option><option value="latest">Sort: Latest</option></select>
      </div>
    </div>
    <div className="task-filters">
      <label className="search"><Search size={17} /><input aria-label="Search complaints" placeholder="Search assigned tasks…" value={query} onChange={change(setQuery)} /></label>
      <select aria-label="Filter by priority" value={priority} onChange={change(setPriority)}><option value="">All Priorities</option>
        {['critical', 'high', 'medium', 'low'].map((value) => <option value={value} key={value}>{value[0].toUpperCase() + value.slice(1)}</option>)}</select>
      <select aria-label="Filter by status" value={status} onChange={change(setStatus)}><option value="">All Statuses</option>
        {Object.entries(statuses).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select>
      <select aria-label="Filter by area" value={ward} onChange={change(setWard)}><option value="">All Areas</option>
        {areas.map((value) => <option key={value}>{value}</option>)}</select>
      <select aria-label="Filter by due date" value={due} onChange={change(setDue)}><option value="">Due Date</option>
        <option value="today">Today</option><option value="week">Next 7 days</option><option value="overdue">Overdue</option></select>
    </div>
    {selected.length > 0 && <div className="task-selection"><span>{selected.length} selected</span>
      <button type="button" className="text-button" onClick={() => setSelection(new Set())}>Clear selection</button></div>}
    {view === 'map' ? <WorkspaceMap items={selected.length ? selected : filtered} openReport={openReport} />
      : <ReportRows items={sliced} worker onStart={onStart} openReport={openReport} busy={busy} loading={loading}
        selection={selection} onToggle={toggleSelection} />}
    {view === 'list' && filtered.length > 0 && <nav className="task-pagination" aria-label="Task pages">
      <span>Showing {(activePage - 1) * pageSize + 1}–{Math.min(activePage * pageSize, filtered.length)} of {filtered.length} tasks</span>
      <button type="button" className="icon-button" aria-label="Previous task page" disabled={activePage === 1} onClick={() => setPage(activePage - 1)}><ChevronLeft size={18} /></button>
      <strong>{activePage}</strong>
      <button type="button" className="icon-button" aria-label="Next task page" disabled={activePage >= pages} onClick={() => setPage(activePage + 1)}><ChevronRight size={18} /></button>
    </nav>}
  </section>;
}

export function WorkerDashboard({ department, items, openReport, loading, onStart, busy }) {
  const count = (status) => items.filter((item) => item.status === status).length;
  return <>
    <PageHero title="Worker Dashboard" subtitle={department || 'Worker Workspace'} Icon={Wrench} />
    <div className="summary-grid three" aria-busy={loading}><SummaryStat label="Assigned" value={items.filter(canStart).length} loading={loading} />
      <SummaryStat label="In Progress" value={count('in_progress')} Icon={RefreshCw} tone="cream" loading={loading} />
      <SummaryStat label="Completed" value={count('resolved')} Icon={CheckCircle2} loading={loading} /></div>
    <TaskBoard items={items} openReport={openReport} loading={loading} onStart={onStart} busy={busy} />
  </>;
}

export function CitizenDashboard({ user, items, openReport, navigate, loading }) {
  const [sort, setSort] = useState('latest');
  const recent = sortItems(items, sort).slice(0, 4);
  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'Good Morning' : hour < 18 ? 'Good Afternoon' : 'Good Evening';
  return <>
    <PageHero title={greeting + ', ' + user.name.split(' ')[0] + '!'} subtitle="Citizen Dashboard" Icon={UserRound} />
    <div className="summary-grid three" aria-busy={loading}><SummaryStat label="Total Reports" value={items.length} loading={loading} />
      <SummaryStat label="Active" value={items.filter((item) => !terminal.includes(item.status)).length} Icon={RefreshCw} tone="cream" loading={loading} />
      <SummaryStat label="Resolved" value={items.filter((item) => item.status === 'resolved').length} Icon={CheckCircle2} loading={loading} /></div>
    <button className="button primary new-report-button" type="button" onClick={() => navigate('create')}><Plus size={24} /> Report a New Issue</button>
    <section className="citizen-recent"><div className="section-head board-heading"><h2>My Recent Complaints{!loading && ` (${recent.length})`}</h2>
      <select aria-label="Sort complaints" value={sort} onChange={(event) => setSort(event.target.value)}>
        <option value="latest">Sort: Latest</option><option value="due">Sort: Due Soon</option>
      </select></div>
      <ReportRows items={recent} loading={loading} openReport={openReport} />
    </section>
  </>;
}

const DAY = 86400000;
function ComplaintTrend({ items }) {
  const [range, setRange] = useState(30);
  const end = Date.now();
  const counts = Array.from({ length: 8 }, () => 0);
  for (const item of items) {
    const age = (end - new Date(item.created_at).getTime()) / DAY;
    if (age >= 0 && age < range) counts[counts.length - 1 - Math.floor(age / (range / counts.length))] += 1;
  }
  const maximum = Math.max(4, ...counts);
  const points = counts.map((value, i) => [i * 480 / (counts.length - 1), 142 - 126 * value / maximum]);
  const line = points.map((p) => p.join(',')).join(' ');
  const ticks = [range, range / 2, 0].map((days) => new Date(end - days * DAY)
    .toLocaleDateString(undefined, { month: 'short', day: 'numeric' }));
  return <section className="card form-card complaint-trend"><div className="section-head">
    <h2><ChartNoAxesCombined size={22} /> Complaint Trend</h2><select aria-label="Complaint trend date range" value={range}
      onChange={(event) => setRange(Number(event.target.value))}><option value={30}>Last 30 Days</option><option value={90}>Last 90 Days</option></select>
  </div><div className="trend-total"><strong>{counts.reduce((a, b) => a + b, 0)}</strong><span>Reports in this view</span></div>
    <div className="chart-frame"><div className="chart-axis" aria-hidden="true">
      {[4, 3, 2, 1, 0].map((part) => <span key={part}>{Math.round(part * maximum / 4)}</span>)}
    </div><div>
      <svg viewBox="0 0 480 150" role="img" aria-label={`Complaint counts across eight intervals: ${counts.join(', ')}`} preserveAspectRatio="none">
        <defs><linearGradient id="trend-fill" x2="0" y2="1"><stop offset="0%" stopColor="#83e1ae" stopOpacity=".7" /><stop offset="100%" stopColor="#e8faf0" stopOpacity=".25" /></linearGradient></defs>
        {[16, 47, 79, 110, 142].map((y) => <line key={y} x1="0" x2="480" y1={y} y2={y} stroke="#dcebe3" />)}
        <polygon points={`0,142 ${line} 480,142`} fill="url(#trend-fill)" />
        <polyline points={line} fill="none" stroke="#00863e" strokeWidth="3" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
      </svg><div className="chart-ticks">{ticks.map((tick) => <span key={tick}>{tick}</span>)}</div>
    </div></div>
  </section>;
}

export function ActivityList({ items, openReport }) {
  const activity = [...items].sort((a, b) => new Date(b.updated_at) - new Date(a.updated_at)).slice(0, 4);
  if (!activity.length) return <p className="muted">Recent complaint updates will appear here.</p>;
  return <ul className="activity-list">{activity.map((item) => {
    const Icon = item.status === 'resolved' ? CheckCircle2 : item.status === 'submitted' ? Plus : RefreshCw;
    return <li key={item.id}><button type="button" onClick={() => openReport(item.id)}>
      <span className="section-icon"><Icon size={18} /></span><span><strong>{item.title} · {statuses[item.status]}</strong>
        <small>{item.tracking_code} · {date(item.updated_at)}</small></span></button></li>;
  })}</ul>;
}

export function AdminDashboard({ items, metrics, openReport, navigate, loading, department }) {
  return <>
    <PageHero title="City Operations Overview" subtitle={department ? department + ' — Administrator' : 'City Operations — Administrator'} Icon={Building2} />
    <div className="summary-grid four" aria-busy={loading}><SummaryStat label="Total Complaints" value={metrics?.total} loading={loading} />
      <SummaryStat label="In Progress" value={metrics?.statuses.in_progress} Icon={RefreshCw} tone="cream" loading={loading} />
      <SummaryStat label="Completed" value={metrics?.statuses.resolved} Icon={CheckCircle2} loading={loading} />
      <SummaryStat label="Overdue" value={metrics?.overdue} Icon={AlertTriangle} tone="rose" loading={loading} /></div>
    <div className="admin-charts"><ComplaintTrend items={items} />
      <section className="card form-card recent-activity"><div className="section-head"><h2><Clock3 size={21} /> Recent Activity</h2>
        <SectionLink onClick={() => navigate('reports')}>View All</SectionLink></div><ActivityList items={items} openReport={openReport} /></section>
    </div>
    <section className="card admin-recent"><div className="section-head"><h2><ClipboardList size={22} /> Recent Complaints</h2>
      <SectionLink onClick={() => navigate('reports')}>View All</SectionLink></div>
      <ReportRows items={items.slice(0, 5)} admin loading={loading} openReport={openReport} />
    </section>
  </>;
}

export function Analytics({ items, metrics }) {
  if (!metrics) return <Loading />;
  const groups = [
    ['Complaints by Status', Object.entries(metrics.statuses).map(([status, total]) => ({ name: statuses[status], total }))],
    ['Complaints by Department', metrics.departments],
    ['Waste Collection by Ward', metrics.waste.map((item) => ({ name: item.ward + ' · ' + readable(item.segregation_status), total: item.total }))],
  ];
  return <><ComplaintTrend items={items} />
    <div className="split">{groups.map(([title, rows]) => <section className="card form-card" key={title}><h2>{title}</h2>
      {rows.map((item) => <div className="bar-row" key={item.name}><span>{item.name}</span><strong>{item.total}</strong>
        <i><i style={{ width: (100 * item.total / Math.max(1, ...rows.map((r) => r.total))) + '%' }} /></i></div>)}
      {!rows.length && <p className="muted">No records yet.</p>}
    </section>)}
    <section className="card form-card"><h2><Activity size={19} /> Operations</h2><div className="metadata">
      <div><small>Awaiting assignment</small><strong>{metrics.unassigned}</strong></div>
      <div><small>Legacy repairs to review</small><strong>{metrics.legacy_review}</strong></div>
      <div><small>Median time to resolve</small><strong>{metrics.median_resolution_hours == null ? '—' : metrics.median_resolution_hours + ' h'}</strong></div>
    </div></section></div>
  </>;
}

export function WorkspaceTools({ search, onSearch, user, openAccount, items, openReport }) {
  const [notifications, setNotifications] = useState(false);
  return <>
    <form className="workspace-search search" onSubmit={(event) => { event.preventDefault(); onSearch(search); }}>
      <Search size={18} /><input aria-label="Search workspace" placeholder={user.role === 'worker' ? 'Search tasks, locations, or work orders…' : 'Search complaints, locations, or ID…'}
        name="search" maxLength={120} value={search} onChange={(event) => onSearch(event.target.value, false)} />
      <button type="submit" className="icon-button" aria-label="Run search"><Filter size={15} /></button>
    </form>
    <div className="workspace-alerts">
      <button type="button" className="icon-button top-bell" aria-label="Recent activity" aria-expanded={notifications}
        onClick={() => setNotifications(!notifications)}><Bell size={20} />{items.length > 0 && <i />}</button>
      <section className="card activity-dropdown motion-dropdown" data-open={notifications} inert={!notifications}>
        <h2>Recent Activity</h2>
        <ActivityList items={items} openReport={(id) => { setNotifications(false); openReport(id); }} /></section>
    </div>
    <button className="workspace-profile" type="button" onClick={openAccount}>
      <span className="avatar">{user.name[0].toUpperCase()}</span><span>{user.name}</span><ChevronRight size={15} />
    </button>
  </>;
}

