import { useCallback, useEffect, useMemo, useState } from 'react';
import { Activity, ArrowDownRight, ArrowUpRight, Building2, CheckCheck, CircleHelp, ClipboardList,
  Clock3, FilePlus2, Gauge, LayoutGrid, ListChecks, LogOut, Menu, Plus, Radar, Recycle,
  Search, Users, X } from 'lucide-react';
import { api, date, post, readable, statuses } from '../services/api';
import { Brand, Empty, Loading, Notice, Status } from '../components';
import Tracking from '../pages/Tracking';
import { Management, WasteGuide, WasteRound } from '../pages/Management';
import ReportDetail from '../pages/ReportDetail';
import ReportForm from '../pages/ReportForm';

const roles = { citizen: 'Citizen', worker: 'Worker', admin: 'Administrator' };
const unavailable = ['resolved', 'cancelled', 'rejected'];
const sections = {
  overview: ['Overview', LayoutGrid], reports: ['Complaints', ClipboardList], create: ['Report an issue', FilePlus2],
  tracking: ['Track a complaint', Radar], workers: ['Workers', Users], departments: ['Departments', Building2],
  collection: ['Collection rounds', Recycle], guide: ['Waste guide', CircleHelp],
};
const roleSections = {
  citizen: ['overview', 'reports', 'create', 'tracking', 'guide'],
  worker: ['overview', 'reports', 'collection'], admin: ['overview', 'reports', 'workers', 'departments'],
};

function route() { return window.location.hash.slice(1) || 'overview'; }

function List({ items, onOpen, compact, loading, showSource }) {
  if (loading) return <Loading />;
  if (!items.length) return <Empty title="No complaints found" message="Complaints that match this view will appear here." />;
  return <div className="complaint-list" role="list">{items.slice(0, compact ? 5 : items.length).map((item) =>
    <div className="complaint-row" key={item.id} role="listitem"><button type="button" onClick={() => onOpen(item.id)}>
      <span className="ticket-icon"><ClipboardList size={20} /></span>
      <span className="ticket-title"><strong>{item.title}</strong><small>{item.category} · {item.department}
        {showSource && <span className="source-tag">{item.submission_type === 'guest' ? 'Guest' : 'Registered citizen'}</span>}</small></span>
      <span className="ticket-date">{date(item.updated_at)}</span>
      <span className={`priority ${item.priority}`}>{item.priority}</span><Status value={item.status} />
      <ArrowUpRight className="ticket-arrow" size={18} />
    </button></div>)}</div>;
}

function Stat({ label, value, Icon }) {
  return <div className="stat"><span className="section-icon"><Icon size={18} /></span>
    <span>{label}</span><strong>{value}</strong></div>;
}

function Chart({ title, rows }) {
  const max = Math.max(1, ...rows.map((row) => row.total));
  return <section className="card form-card chart"><h2>{title}</h2>
    {rows.map((row) => <div className="bar-row" key={row.name}><span>{row.name}</span><strong>{row.total}</strong>
      <i><i style={{ width: `${row.total / max * 100}%` }} /></i></div>)}
    {!rows.length && <p className="muted">No records yet.</p>}</section>;
}

function Overview({ user, items, metrics, openReport, navigate, loading }) {
  const admin = user.role === 'admin';
  const open = items.filter((report) => !unavailable.includes(report.status)).length;
  const resolved = items.filter((report) => report.status === 'resolved').length;
  const reviewing = items.filter((report) => ['pending_approval', 'pending_confirmation'].includes(report.status)).length;
  return <>
    {user.role === 'citizen' && <div className="dashboard-hero">
      <div><h2>See an issue in your neighborhood?</h2><p>Share a photo and location so the right team can take action.</p>
        <button className="button white" onClick={() => navigate('create')}><Plus size={17} /> Report an issue</button></div>
      <Activity className="dashboard-art" strokeWidth={0.75} />
    </div>}
    {admin && metrics ? <>
      <div className="stats"><Stat Icon={ClipboardList} label="Total complaints" value={metrics.total} />
        <Stat Icon={Clock3} label="Overdue" value={metrics.overdue} /><Stat Icon={Gauge} label="High priority" value={metrics.high_priority} />
        <Stat Icon={CheckCheck} label="Resolved" value={metrics.statuses.resolved} /></div>
      <div className="split"><Chart title="Complaints by status"
        rows={Object.entries(metrics.statuses).map(([name, total]) => ({ name: statuses[name], total }))} />
        <div className="detail-stack"><Chart title="Complaints by department" rows={metrics.departments} />
          <section className="card form-card"><h2>Operations</h2>
            <div className="metadata"><div><small>Awaiting assignment</small><strong>{metrics.unassigned}</strong></div>
              <div><small>Legacy repairs to review</small><strong>{metrics.legacy_review}</strong></div>
              <div><small>Median time to resolve</small><strong>{metrics.median_resolution_hours == null
                ? '—' : `${metrics.median_resolution_hours} h`}</strong></div></div></section>
          <Chart title="Waste collection by ward" rows={metrics.waste.map((item) => ({
            name: `${item.ward} · ${readable(item.segregation_status)}`, total: item.total,
          }))} /></div></div>
    </> : !admin && <div className="stats"><Stat Icon={ClipboardList} label="Total complaints" value={items.length} />
      <Stat Icon={Clock3} label="Open" value={open} /><Stat Icon={ListChecks} label="Under review" value={reviewing} />
      <Stat Icon={CheckCheck} label="Resolved" value={resolved} /></div>}
    <section className="card queue-card"><div className="section-head"><div><h2>Recent complaints</h2>
      <p className="muted">Follow the latest activity on your queue.</p></div>
      <button className="button secondary small" onClick={() => navigate('reports')}>View all <ArrowDownRight size={16} /></button>
    </div><List items={items} onOpen={openReport} compact loading={loading} showSource={admin} /></section>
  </>;
}

const noCatalog = { categories: [], departments: [], wards: [] };

export default function Portal({ user, onExit }) {
  const [page, setPage] = useState(route);
  const [menu, setMenu] = useState(false);
  const [catalog, setCatalog] = useState(noCatalog);
  const [reports, setReports] = useState([]);
  const [metrics, setMetrics] = useState(null);
  const [workers, setWorkers] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState('');
  const [filter, setFilter] = useState({ q: '', status: '', department: '', worker: '' });
  const [queuePage, setQueuePage] = useState(1);
  const [adminQueue, setAdminQueue] = useState(null);
  const [queueError, setQueueError] = useState('');
  const adminMode = user.role === 'admin';
  const canCollectWaste = catalog.departments.some((department) => department.id === user.department_id
    && department.code === 'waste' && department.active);
  const workspaceSections = roleSections[user.role].filter((section) => section !== 'collection' || canCollectWaste);
  const reportId = page.startsWith('report/') ? page.split('/')[1] : '';
  const active = reportId ? 'reports' : workspaceSections.includes(page) ? page : 'overview';
  useEffect(() => {
    const check = () => { setPage(route()); setMenu(false); };
    window.addEventListener('hashchange', check);
    return () => window.removeEventListener('hashchange', check);
  }, []);
  const navigate = useCallback((next) => { setNotice(''); window.location.hash = next; setPage(next); setMenu(false); }, []);
  const openReport = (id) => navigate(`report/${id}`);
  const refresh = useCallback(async () => {
    const request = { actor: user.id };
    const requests = [api(adminMode ? '/admin/reports?page_size=5' : '/reports', request), api('/catalog', request)];
    if (adminMode) requests.push(api('/admin/metrics', request), api('/admin/workers', request));
    try {
      const [queue, configuration, counts, staff] = await Promise.all(requests);
      setReports(adminMode ? queue.items : queue); setCatalog(configuration);
      if (counts) { setMetrics(counts); setWorkers(staff); }
      setError('');
    } catch (err) { setError(err.message); }
    finally { setLoading(false); }
  }, [adminMode, user.id]);
  useEffect(() => {
    refresh();
    const interval = window.setInterval(refresh, 10000);
    return () => window.clearInterval(interval);
  }, [refresh]);
  useEffect(() => {
    if (!adminMode || active !== 'reports' || reportId) return undefined;
    const controller = new AbortController();
    const params = new URLSearchParams({ page: queuePage });
    for (const [name, value] of Object.entries(filter)) {
      if (value.trim()) params.set(name, value.trim());
    }
    async function load() {
      try {
        const loaded = await api(`/admin/reports?${params}`, { signal: controller.signal, actor: user.id });
        const last = Math.max(1, Math.ceil(loaded.total / loaded.page_size));
        if (queuePage > last) setQueuePage(last);
        else { setAdminQueue(loaded); setQueueError(''); }
      } catch (err) {
        if (err.name !== 'AbortError') setQueueError(err.message);
      }
    }
    const first = window.setTimeout(load, 160);
    const interval = window.setInterval(load, 10000);
    return () => { controller.abort(); window.clearTimeout(first); window.clearInterval(interval); };
  }, [adminMode, active, reportId, queuePage, filter, user.id]);
  const visibleReports = useMemo(() => reports.filter((item) => {
    const query = filter.q.trim().toLowerCase();
    return (!filter.status || item.status === filter.status) &&
      (!filter.department || item.department_id === filter.department) &&
      (!filter.worker || item.assigned_worker_id === filter.worker) &&
      (!query || [item.title, item.tracking_code].some((field) => field.toLowerCase().includes(query)));
  }), [filter, reports]);
  function changeFilter(name, value) {
    setFilter((previous) => ({ ...previous, [name]: value }));
    if (adminMode) { setAdminQueue(null); setQueuePage(1); }
  }
  function showPage(next) { setAdminQueue(null); setQueuePage(next); }
  const lastPage = adminQueue ? Math.max(1, Math.ceil(adminQueue.total / adminQueue.page_size)) : 1;
  const heading = active === 'overview' ? (user.role === 'citizen' ? `Welcome, ${user.name.split(' ')[0]}` : `${roles[user.role]} overview`)
    : active === 'reports' && user.role === 'citizen' ? 'My complaints' : sections[active][0];
  async function logout() {
    try { await post('/auth/logout', undefined, { actor: user.id }); onExit(); }
    catch (err) { if (err.status === 401) onExit(); else setError(err.message); }
  }
  function createDone(created) {
    openReport(created.id);
    setNotice(created.linked ? `Linked to an existing complaint. Tracking code ${created.tracking_code}`
      : `Complaint submitted. Tracking code ${created.tracking_code}`);
    refresh();
  }
  return <div className="portal">
    <aside className={`sidebar ${menu ? 'sidebar-open' : ''}`}>
      <button className="brand-button" onClick={() => navigate('overview')}><Brand /></button>
      <div className="nav-label">{roles[user.role]} workspace</div>
      <nav aria-label="Workspace">{workspaceSections.map((name) => {
        const [label, Icon] = sections[name];
        return <a key={name} href={`#${name}`} onClick={() => navigate(name)} aria-current={active === name ? 'page' : undefined}>
          <Icon size={18} />{name === 'reports' && user.role === 'citizen' ? 'My complaints' : label}</a>;
      })}</nav>
      <div className="sidebar-bottom"><div className="sidebar-profile"><span className="avatar">{user.name[0].toUpperCase()}</span>
        <div><strong>{user.name}</strong><small>{roles[user.role]}</small></div>
        <button className="icon-button" aria-label="Sign out" title="Sign out" onClick={logout}><LogOut size={18} /></button></div></div>
    </aside>
    <div className="workspace"><header className="topbar">
      <button className="icon-button mobile-menu" aria-label={menu ? 'Close navigation' : 'Open navigation'} onClick={() => setMenu(!menu)}>
        {menu ? <X size={22} /> : <Menu size={22} />}</button>
      <span>{sections[active][0]}</span>{user.is_demo && <span className="demo-label">Demo account</span>}</header>
      <main className="work-content"><Notice>{error}</Notice><Notice good>{notice}</Notice>
        {!reportId && <div className="page-heading"><div><h1>{heading}</h1>
          <p className="muted">{active === 'overview' ? 'Smart Civic Issue Reporting & Resolution System'
            : active === 'reports' ? 'Search complaints and follow their progress.' : null}</p></div>
          {active === 'reports' && user.role === 'citizen' && <button className="button primary" onClick={() => navigate('create')}><Plus size={17} /> Report an issue</button>}</div>}
        {reportId ? <ReportDetail key={reportId} id={reportId} user={user} onBack={() => navigate('reports')} onUpdate={refresh} />
          : active === 'overview' ? <Overview user={user} items={reports} metrics={metrics} openReport={openReport} navigate={navigate} loading={loading} />
          : active === 'create' ? <ReportForm catalog={catalog} onCreated={createDone} user={user} />
          : active === 'tracking' ? <Tracking compact />
          : active === 'guide' ? <WasteGuide />
          : active === 'collection' ? <WasteRound />
          : active === 'workers' || active === 'departments' ? <Management key={active} mode={active} workers={workers} catalog={catalog} onUpdate={refresh} />
          : <section className="card queue-card"><div className="filters">
            <label className="search"><Search size={17} /><input aria-label="Search complaints" placeholder="Search title or tracking code"
              value={filter.q} maxLength={120} onChange={(event) => changeFilter('q', event.target.value)} /></label>
            <select aria-label="Filter by status" value={filter.status} onChange={(event) => changeFilter('status', event.target.value)}>
              <option value="">All statuses</option>{Object.entries(statuses).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>
            {user.role === 'admin' && <><select aria-label="Filter by department" value={filter.department}
              onChange={(event) => changeFilter('department', event.target.value)}><option value="">All departments</option>
              {catalog.departments.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
              <select aria-label="Filter by worker" value={filter.worker} onChange={(event) => changeFilter('worker', event.target.value)}>
                <option value="">All workers</option>{workers.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></>}
          </div>
          <Notice>{queueError}</Notice>
          {(!adminMode || adminQueue || !queueError) && <List items={adminMode ? adminQueue?.items ?? [] : visibleReports}
            onOpen={openReport} loading={adminMode ? !adminQueue : loading} showSource={adminMode} />}
          {adminQueue && adminMode && <nav className="pagination" aria-label="Complaint pages">
            <span>Page {adminQueue.page} of {lastPage} · {adminQueue.total} complaints</span>
            <button className="button secondary small" disabled={adminQueue.page <= 1} onClick={() => showPage(adminQueue.page - 1)}>Previous page</button>
            <button className="button secondary small" disabled={adminQueue.page >= lastPage} onClick={() => showPage(adminQueue.page + 1)}>Next page</button>
          </nav>}</section>}
      </main>
    </div>
  </div>;
}

