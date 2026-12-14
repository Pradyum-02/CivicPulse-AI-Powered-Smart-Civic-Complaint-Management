import { useCallback, useEffect, useMemo, useState } from 'react';
import { Building2, ChartNoAxesCombined, CircleHelp, ClipboardCheck, ClipboardList, CloudUpload,
  FilePlus2, FileText, History, Home, LogOut, MapPin, Menu, Plus, Radar, Recycle, Search, Settings, UserRound,
  Users, Wrench, X, Zap } from 'lucide-react';
import { pollVisible, updateIfChanged } from '../services/poll';
import { api, post, statuses } from '../services/api';
import { Brand, Notice } from '../components';
import { MobileNav, Park } from '../components/CivicUI';
import { ProfileSkeleton } from '../components/Loading';
import Tracking from '../pages/Tracking';
import { Management, WasteGuide, WasteRound } from '../pages/Management';
import ReportDetail from '../pages/ReportDetail';
import ReportForm from '../pages/ReportForm';
import { AdminDashboard, Analytics, CitizenDashboard, historyStatuses, ReportRows, TaskBoard,
  WorkerDashboard, WorkspaceMap, WorkspaceTools } from './Dashboard';

const roles = { citizen: 'Citizen', worker: 'Worker', admin: 'Administrator' };
const sections = {
  overview: ['Dashboard', Home], reports: ['Complaints', ClipboardList], create: ['Report an issue', FilePlus2],
  tracking: ['Track a complaint', Radar], workers: ['Workers', Users], departments: ['Departments', Building2],
  collection: ['Collection rounds', Recycle], guide: ['Waste guide', CircleHelp], map: ['Map', MapPin],
  history: ['History', History], account: ['Account', UserRound], proof: ['Upload Proof', CloudUpload],
  orders: ['Work Orders', Wrench], review: ['Review Queue', ClipboardCheck], analytics: ['Analytics', ChartNoAxesCombined],
  exports: ['Reports', FileText], settings: ['Settings', Settings], help: ['Help & Support', CircleHelp],
};
const roleSections = {
  citizen: ['overview', 'reports', 'create', 'tracking', 'map', 'guide', 'account'],
  worker: ['overview', 'reports', 'proof', 'history', 'map', 'exports', 'collection', 'account', 'help'],
  admin: ['overview', 'reports', 'review', 'orders', 'workers', 'departments', 'analytics', 'exports', 'settings', 'account', 'help'],
};
const mobile = {
  citizen: [{ id: 'overview', name: 'Home', Icon: Home }, { id: 'reports', name: 'Reports', Icon: ClipboardList },
    { id: 'map', name: 'Map', Icon: MapPin }, { id: 'account', name: 'Account', Icon: UserRound }],
  worker: [{ id: 'overview', name: 'Tasks', Icon: ClipboardList }, { id: 'map', name: 'Map', Icon: MapPin },
    { id: 'history', name: 'History', Icon: History }, { id: 'account', name: 'Account', Icon: UserRound }],
};
const noCatalog = { categories: [], departments: [], wards: [] };

export default function Portal({ user, onExit, page, motion, onNavigate }) {
  const [menu, setMenu] = useState(false);
  const [catalog, setCatalog] = useState(noCatalog);
  const [reports, setReports] = useState([]);
  const [metrics, setMetrics] = useState(null);
  const [workers, setWorkers] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState('');
  const [globalSearch, setGlobalSearch] = useState('');
  const [taskSearch, setTaskSearch] = useState('');
  const [starting, setStarting] = useState('');
  const [filter, setFilter] = useState({ q: '', status: '', department: '', worker: '' });
  const [queuePage, setQueuePage] = useState(1);
  const [filteredQueue, setAdminQueue] = useState(null);
  const [reportTotal, setReportTotal] = useState(null);
  const adminMode = user.role === 'admin';
  const canCollectWaste = catalog.departments.some((department) => department.id === user.department_id
    && department.code === 'waste' && department.active);
  const workspaceSections = roleSections[user.role].filter((section) => section !== 'collection' || canCollectWaste);
  const reportId = page.startsWith('report/') ? page.split('/')[1] : '';
  const active = reportId ? 'reports' : workspaceSections.includes(page) ? page : 'overview';
  const queueTab = ['reports', 'orders', 'review'].includes(active);
  const queueKey = JSON.stringify([active, queuePage, filter]);
  const department = catalog.departments.find((item) => item.id === user.department_id)?.name;
  const nav = mobile[user.role];
  const getMobilePage = (section) => user.role === 'worker' && ['reports', 'proof', 'exports'].includes(section)
    ? 'overview' : section;
  const mobilePage = getMobilePage(active);
  useEffect(() => {
    const close = () => { setMenu(false); setNotice(''); };
    window.addEventListener('popstate', close);
    return () => window.removeEventListener('popstate', close);
  }, []);
  function navigate(next, hint) {
    setNotice('');
    setMenu(false);
    const fromTab = nav?.findIndex(({ id }) => id === mobilePage);
    const toTab = nav?.findIndex(({ id }) => id === getMobilePage(next));
    const tabMotion = fromTab >= 0 && toTab >= 0 && fromTab !== toTab
      ? (toTab < fromTab ? 'back' : 'forward') : undefined;
    onNavigate(next, hint ?? tabMotion);
  }
  function followSection(event, section) {
    if (event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
    event.preventDefault();
    navigate(section);
  }
  const openReport = (id) => navigate(`report/${id}`);
  const needsWorkers = adminMode && !reportId && (queueTab || active === 'workers' || active === 'departments');
  const refresh = useCallback(async (signal) => {
    const request = { actor: user.id, signal };
    const requests = [api(adminMode ? '/admin/reports?page_size=100' : '/reports', request), api('/catalog', request)];
    if (adminMode) requests.push(api('/admin/metrics', request));
    if (needsWorkers) requests.push(api('/admin/workers', request));
    try {
      const [queue, configuration, counts, staff] = await Promise.all(requests);
      if (signal?.aborted) return;
      updateIfChanged(setReports, adminMode ? queue.items : queue);
      updateIfChanged(setCatalog, configuration);
      if (adminMode) setReportTotal(queue.total);
      if (counts) updateIfChanged(setMetrics, counts);
      if (staff) updateIfChanged(setWorkers, staff);
      setError('');
    } catch (err) { if (!signal?.aborted) setError(err.message); }
    finally { if (!signal?.aborted) setLoading(false); }
  }, [adminMode, needsWorkers, user.id]);
  useEffect(() => {
    const controller = new AbortController();
    const stop = pollVisible(() => refresh(controller.signal), 30000);
    return () => { stop(); controller.abort(); };
  }, [refresh]);
  // The workspace already receives the first 100 reports in server order.
  const offset = (queuePage - 1) * 10;
  const reusePage = adminMode && active === 'reports' && !reportId && reportTotal !== null
    && offset < 100 && (offset === 0 || offset < reports.length) && !Object.values(filter).some(v => v.trim());
  const adminQueue = reusePage
    ? { key: queueKey, data: { items: reports.slice(offset, offset + 10), total: reportTotal, page: queuePage, page_size: 10 } }
    : filteredQueue;
  useEffect(() => {
    if (reusePage) return undefined;
    if (!adminMode || !queueTab || reportId) return undefined;
    const controller = new AbortController();
    const params = new URLSearchParams({ page: queuePage });
    if (active === 'orders') params.set('status', 'assigned');
    if (active === 'review') params.set('status', 'pending_approval');
    for (const [name, value] of Object.entries(filter)) {
      if (value.trim() && (name !== 'status' || active === 'reports')) params.set(name, value.trim());
    }
    async function load() {
      try {
        const loaded = await api(`/admin/reports?${params}`, { signal: controller.signal, actor: user.id });
        const last = Math.max(1, Math.ceil(loaded.total / loaded.page_size));
        if (queuePage > last) setQueuePage(last);
        else updateIfChanged(setAdminQueue, { key: queueKey, data: loaded });
      } catch (err) {
        if (err.name !== 'AbortError') {
          setAdminQueue((previous) => ({ key: queueKey, error: err.message,
            data: previous?.key === queueKey ? previous.data : null }));
        }
      }
    }
    const stop = pollVisible(load, 30000, 160);
    return () => { controller.abort(); stop(); };
  }, [adminMode, reusePage, active, queueTab, reportId, queuePage, filter, queueKey, user.id]);
  const visibleReports = useMemo(() => reports.filter((item) => {
    const query = filter.q.trim().toLowerCase();
    return (!filter.status || item.status === filter.status) &&
      (!filter.department || item.department_id === filter.department) &&
      (!filter.worker || item.assigned_worker_id === filter.worker) &&
      (!query || [item.title, item.tracking_code].some((field) => field.toLowerCase().includes(query)));
  }), [filter, reports]);
  function changeFilter(name, value) {
    setFilter((previous) => ({ ...previous, [name]: value }));
    if (adminMode) setQueuePage(1);
  }
  const queue = adminQueue?.key === queueKey ? adminQueue.data : null;
  const queueError = adminQueue?.key === queueKey ? adminQueue.error : '';
  const lastPage = queue ? Math.max(1, Math.ceil(queue.total / queue.page_size)) : 1;
  const heading = active === 'reports' && user.role === 'citizen' ? 'My Complaints' : sections[active][0];
  async function logout() {
    try { await post('/auth/logout', undefined, { actor: user.id }); onExit(); }
    catch (err) { if (err.status === 401) onExit(); else setError(err.message); }
  }
  function createDone(created) {
    openReport(created.id);
    setNotice({ page: `report/${created.id}`, message: created.linked ? `Linked to an existing complaint. Tracking code ${created.tracking_code}`
      : `Complaint submitted successfully. Tracking code ${created.tracking_code}` });
    refresh();
  }

  async function startTask(item) {
    if (starting) return;
    setStarting(item.id);
    try {
      await post(`/reports/${item.id}/actions/start`, {}, { actor: user.id });
      openReport(item.id);
      refresh();
    } catch (err) { setError(err.message); }
    finally { setStarting(''); }
  }
  function searchWorkspace(value, submit = true) {
    setGlobalSearch(value);
    if (!submit) return;
    if (user.role === 'worker') setTaskSearch(value);
    else changeFilter('q', value);
    navigate('reports');
  }
  function exportReport() {
    const rows = Object.entries(metrics?.statuses ?? {}).map(([status, total]) => [statuses[status], total]);
    const blob = new window.Blob([['Status,Count', ...rows.map((row) => row.join(','))].join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = Object.assign(document.createElement('a'), { href: url, download: 'civicpulse-complaints.csv' });
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 500);
  }

  const workerMode = user.role === 'worker';
  const taskProps = { openReport, loading, onStart: startTask, busy: starting };
  const count = { reports: adminMode ? metrics?.total : workerMode ? reports.filter((r) => ['assigned', 'reopened', 'in_progress'].includes(r.status)).length : null,
    review: metrics?.legacy_review };

  return <div className={`portal portal-${user.role}`}>
    <aside id="workspace-navigation" className={`sidebar ${menu ? 'sidebar-open' : ''}`}>
      <button className="brand-button" onClick={() => navigate('overview')}><Brand /></button>
      <div className="nav-label">{adminMode ? 'Administrator' : roles[user.role] + ' Workspace'}</div>
      <nav aria-label="Workspace">{workspaceSections.map((name) => {
        const [label, Icon] = sections[name];
        const display = name === 'reports' && !adminMode ? workerMode ? 'My Tasks' : 'My complaints' : label;
        return <a key={name} href={`#${name}`} aria-label={name === 'reports' && (adminMode || workerMode) ? 'Complaints' : undefined}
          onClick={(event) => followSection(event, name)} aria-current={active === name ? 'page' : undefined}>
          <Icon size={18} /><span>{display}</span>{count[name] > 0 && <small className="nav-count">{count[name]}</small>}
        </a>;
      })}</nav>
      {adminMode && <section className="sidebar-quick"><h2><Zap size={17} /> Quick Actions</h2>
        <a href="/report" className="button primary small"><Plus size={16} /> New Complaint</a>
        <button type="button" className="button secondary small" onClick={() => { changeFilter('status', 'submitted'); navigate('reports'); }}><Users size={16} /> Assign Work</button>
        <button type="button" className="button secondary small" disabled={!metrics} onClick={exportReport}><FileText size={16} /> Create Report</button></section>}
      <button type="button" className="button secondary sidebar-mobile-logout" onClick={logout}><LogOut size={16} /> Sign out</button>
      <Park className="sidebar-art" />
    </aside>
    <div className="workspace"><header className="topbar">
      <button className="icon-button mobile-menu" aria-label={menu ? 'Close navigation' : 'Open navigation'}
        aria-expanded={menu} aria-controls="workspace-navigation" onClick={() => setMenu(!menu)}>
        {menu ? <X size={22} /> : <Menu size={22} />}</button>
      <button type="button" className="brand-button workspace-mobile-brand" onClick={() => navigate('overview')}><Brand /></button>
      <nav className="workspace-mobile-links" aria-label="Workspace shortcuts">
        <a href="#overview" onClick={(event) => followSection(event, 'overview')} aria-current={active === 'overview' ? 'page' : undefined}>Home</a>
        <a href="/#about">About</a><a href="/#help">Help</a>
      </nav>
      <WorkspaceTools search={globalSearch} onSearch={searchWorkspace} user={user} openAccount={() => navigate('account')}
        items={reports} openReport={openReport} />
      <button className="icon-button workspace-logout" aria-label="Sign out" title="Sign out" onClick={logout}><LogOut size={18} /></button>
    </header>
      <main key={page} className="work-content route-view" data-motion={motion} tabIndex={-1}>
        <Notice>{error}</Notice><Notice good>{notice?.page === page ? notice.message : ''}</Notice>
        {!reportId && active !== 'overview' && !(workerMode && ['reports', 'proof', 'history', 'exports'].includes(active)) &&
          <div className="page-heading"><h1>{heading}</h1>
            {active === 'reports' && user.role === 'citizen' && <button className="button primary" onClick={() => navigate('create')}><Plus size={17} /> Report an issue</button>}
          </div>}
        {reportId ? <ReportDetail id={reportId} user={user} onBack={() => navigate('reports', 'back')} onUpdate={refresh} />
          : active === 'overview' ? (adminMode ? <AdminDashboard items={reports} metrics={metrics} department={department}
            openReport={openReport} navigate={navigate} loading={loading} /> : workerMode ? <WorkerDashboard items={reports} department={department} {...taskProps} />
            : <CitizenDashboard user={user} items={reports} openReport={openReport} navigate={navigate} loading={loading} />)
          : active === 'create' ? <ReportForm catalog={catalog} onCreated={createDone} user={user} />
          : active === 'tracking' ? <Tracking compact />
          : active === 'guide' ? <WasteGuide />
          : active === 'collection' ? <WasteRound />
          : active === 'map' ? <WorkspaceMap items={reports} openReport={openReport} />
          : active === 'analytics' ? <Analytics items={reports} metrics={metrics} />
          : ['account', 'settings'].includes(active) ? <section className="card form-card"><h2>{user.name}</h2>
            <p>{user.login_id}</p>{loading && user.department_id ? <ProfileSkeleton />
              : <p className="muted">{department || roles[user.role]}</p>}
            {user.is_demo && <span className="demo-label">Demo account</span>}
            <button type="button" className="button secondary" onClick={logout}><LogOut size={16} /> Sign out</button>
          </section>
          : active === 'help' ? <section className="card form-card"><h2>Help & Support</h2>
            <a href="/#help">How CivicPulse works</a><a href="/track">Track a complaint</a></section>
          : active === 'exports' && adminMode ? <section className="card form-card"><h2>Complaint status report</h2>
            <button className="button primary" type="button" disabled={!metrics} onClick={exportReport}><FileText size={17} /> Download CSV</button></section>
          : active === 'workers' || active === 'departments' ? <Management key={active} mode={active} workers={workers} catalog={catalog} onUpdate={refresh} />
          : workerMode ? <TaskBoard key={active + taskSearch} mode={active === 'exports' ? 'history' : active}
            initialQuery={taskSearch} items={active === 'proof' ? reports.filter((r) => r.status === 'in_progress')
              : ['history', 'exports'].includes(active) ? reports.filter((r) => historyStatuses.includes(r.status)) : reports} {...taskProps} />
          : <section className="card queue-card"><div className="filters">
            <label className="search"><Search size={17} /><input aria-label="Search complaints" placeholder="Search title or tracking code"
              value={filter.q} maxLength={120} onChange={(event) => changeFilter('q', event.target.value)} /></label>
            {active === 'reports' && <select aria-label="Filter by status" value={filter.status} onChange={(event) => changeFilter('status', event.target.value)}>
              <option value="">All statuses</option>{Object.entries(statuses).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>}
            {adminMode && <><select aria-label="Filter by department" value={filter.department}
              onChange={(event) => changeFilter('department', event.target.value)}><option value="">All departments</option>
              {catalog.departments.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
              <select aria-label="Filter by worker" value={filter.worker} onChange={(event) => changeFilter('worker', event.target.value)}>
                <option value="">All workers</option>{workers.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></>}
          </div>
          <Notice>{queueError}</Notice>
          {(!adminMode || queue || !queueError) && <ReportRows items={adminMode ? queue?.items ?? [] : visibleReports}
            openReport={openReport} loading={adminMode ? !queue : loading} admin={adminMode} />}
          {queue && adminMode && <nav className="pagination" aria-label="Complaint pages">
            <span>Page {queue.page} of {lastPage} · {queue.total} complaints</span>
            <button className="button secondary small" disabled={queue.page <= 1} onClick={() => setQueuePage(queue.page - 1)}>Previous page</button>
            <button className="button secondary small" disabled={queue.page >= lastPage} onClick={() => setQueuePage(queue.page + 1)}>Next page</button>
          </nav>}</section>}
      </main>
    </div>
    {nav && <MobileNav links={nav} current={mobilePage} onSelect={navigate} />}
  </div>;
}
