import { useEffect, useRef, useState } from 'react';
import { api, sessionChangedEvent } from './services/api';
import { Brand, Loading } from './components';
import Portal from './layouts/Portal';
import { Home, PublicLayout } from './pages/Home';
import AuthScreen from './pages/AuthScreen';
import GuestReport from './pages/GuestReport';
import Tracking from './pages/Tracking';
import { portalPath } from './utils/portal';
import './public.css';

const authPages = { '/login': 'login', '/register': 'register', '/admin/login': 'admin' };
const protectedRoles = { '/admin': 'admin', '/worker': 'worker', '/citizen': 'citizen' };

export default function App() {
  const [user, setUser] = useState(undefined);
  const [path, setPath] = useState(window.location.pathname.replace(/\/$/, '') || '/');
  const [receipt, setReceipt] = useState(null);
  const [trackingCode, setTrackingCode] = useState('');
  const sessionRequest = useRef(null);
  const sessionChannel = useRef(null);
  useEffect(() => {
    async function refreshSession() {
      sessionRequest.current?.abort();
      const request = new AbortController();
      sessionRequest.current = request;
      try {
        const account = await api('/auth/me', { signal: request.signal });
        if (!request.signal.aborted) setUser(account);
      } catch (error) {
        if (!request.signal.aborted) {
          setUser((previous) => error.status === 401 || previous === undefined ? null : previous);
        }
      }
    }
    const syncPath = () => setPath(window.location.pathname.replace(/\/$/, '') || '/');
    const channel = window.BroadcastChannel ? new window.BroadcastChannel('civicpulse-auth') : null;
    sessionChannel.current = channel;
    channel?.addEventListener('message', refreshSession);
    window.addEventListener('popstate', syncPath);
    window.addEventListener('focus', refreshSession);
    window.addEventListener(sessionChangedEvent, refreshSession);
    refreshSession();
    return () => {
      sessionRequest.current?.abort();
      channel?.close();
      window.removeEventListener('popstate', syncPath);
      window.removeEventListener('focus', refreshSession);
      window.removeEventListener(sessionChangedEvent, refreshSession);
    };
  }, []);

  function navigate(destination, fragment = '') {
    window.history.pushState(null, '', destination + fragment);
    setPath(destination);
    window.scrollTo(0, 0);
  }
  function updateSession(account) {
    sessionRequest.current?.abort();
    setUser(account);
    sessionChannel.current?.postMessage('changed');
  }
  function signedIn(account) {
    updateSession(account);
    navigate(portalPath[account.role], '#overview');
  }

  if (user === undefined) return <main className="boot"><Brand /><Loading /></main>;
  const requiredRole = protectedRoles[path];
  const legacyPortal = path === '/' && user && /^#(?:overview|reports|report\/|create|tracking|workers|departments|collection|guide)/.test(window.location.hash);
  if (requiredRole || path === '/portal' || legacyPortal) {
    if (user && (!requiredRole || user.role === requiredRole)) {
      return <Portal key={user.id} user={user} onExit={() => { updateSession(null); navigate(path === '/admin' ? '/admin/login' : '/'); }} />;
    }
    const notice = user && requiredRole && user.role !== requiredRole
      ? `This browser is signed in as ${user.login_id}. Sign in as ${requiredRole === 'admin' ? 'an administrator' : `a ${requiredRole}`} to open this workspace.`
      : '';
    return <PublicLayout user={user}><AuthScreen mode={path === '/admin' ? 'admin' : 'login'} notice={notice} onAuth={signedIn} /></PublicLayout>;
  }
  if (authPages[path]) return <PublicLayout user={user}><AuthScreen mode={authPages[path]} onAuth={signedIn} /></PublicLayout>;
  if (path === '/report') {
    return <PublicLayout user={user}><GuestReport receipt={receipt} onCreated={(value) => { setReceipt(value); window.scrollTo(0, 0); }}
      onTrack={() => { setTrackingCode(receipt.tracking_code); setReceipt(null); navigate('/track'); }}
      onHome={() => { setReceipt(null); navigate('/'); }} /></PublicLayout>;
  }
  if (path === '/track') {
    return <PublicLayout user={user}><div className="public-page tracking-page">
      <Tracking initialCode={trackingCode} />
    </div></PublicLayout>;
  }
  return <PublicLayout user={user}><Home /></PublicLayout>;
}
