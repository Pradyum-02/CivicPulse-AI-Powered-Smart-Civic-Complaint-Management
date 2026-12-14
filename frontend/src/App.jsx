import { useEffect, useRef, useState } from 'react';
import { api, sessionChangedEvent } from './services/api';
import { Brand } from './components';
import { BootScreen } from './components/Loading';
import Portal from './layouts/Portal';
import { Home, PublicLayout } from './pages/Home';
import AuthScreen from './pages/AuthScreen';
import GuestReport from './pages/GuestReport';
import Tracking from './pages/Tracking';
import { portalPath } from './utils/portal';
import { useNavigation } from './utils/navigation';
import './public.css';

const authPages = { '/login': 'login', '/register': 'register', '/admin/login': 'admin' };
const protectedRoles = { '/admin': 'admin', '/worker': 'worker', '/citizen': 'citizen' };

export default function App() {
  const [user, setUser] = useState(undefined);
  const { location: { path, hash, motion }, navigate } = useNavigation();
  const [boot, setBoot] = useState(true);
  const [receipt, setReceipt] = useState(null);
  const [trackingCode, setTrackingCode] = useState('');
  const sessionRequest = useRef(null);
  const sessionChannel = useRef(null);
  useEffect(() => {
    function onFocus() {
      // A focus event can arrive while the initial session check is in flight.
      if (!sessionRequest.current) refreshSession();
    }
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
      } finally {
        if (sessionRequest.current === request) sessionRequest.current = null;
      }
    }
    const channel = window.BroadcastChannel ? new window.BroadcastChannel('civicpulse-auth') : null;
    sessionChannel.current = channel;
    channel?.addEventListener('message', refreshSession);
    window.addEventListener('focus', onFocus);
    window.addEventListener(sessionChangedEvent, refreshSession);
    refreshSession();
    return () => {
      sessionRequest.current?.abort();
      channel?.close();
      window.removeEventListener('focus', onFocus);
      window.removeEventListener(sessionChangedEvent, refreshSession);
    };
  }, []);

  function updateSession(account) {
    sessionRequest.current?.abort();
    setUser(account);
    sessionChannel.current?.postMessage('changed');
  }
  function signedIn(account) {
    updateSession(account);
    navigate(portalPath[account.role], '#overview');
  }

  const requiredRole = protectedRoles[path];
  const legacyPortal = path === '/' && user && /^#(?:overview|reports|report\/|create|tracking|workers|departments|collection|guide)/.test(hash);
  let screen;
  if (requiredRole || path === '/portal' || legacyPortal) {
    if (user && (!requiredRole || user.role === requiredRole)) {
      screen = <Portal key={user.id} user={user} page={hash.slice(1) || 'overview'} motion={motion}
        onNavigate={(next, hint) => navigate(path, '#' + next, hint)}
        onExit={() => { updateSession(null); navigate(path === '/admin' ? '/admin/login' : '/'); }} />;
    } else {
      const notice = user && requiredRole && user.role !== requiredRole
        ? `This browser is signed in as ${user.login_id}. Sign in as ${requiredRole === 'admin' ? 'an administrator' : `a ${requiredRole}`} to open this workspace.`
        : '';
      screen = <AuthScreen mode={path === '/admin' ? 'admin' : 'login'} notice={notice} onAuth={signedIn} />;
    }
  } else if (authPages[path]) screen = <AuthScreen mode={authPages[path]} onAuth={signedIn} />;
  else if (path === '/report') {
    screen = <GuestReport receipt={receipt} onCreated={(value) => { setReceipt(value); window.scrollTo(0, 0); }}
      onTrack={() => { setTrackingCode(receipt.tracking_code); setReceipt(null); navigate('/track'); }}
      onHome={() => { setReceipt(null); navigate('/'); }} />;
  } else if (path === '/track') {
    screen = <div className="public-page tracking-page"><Tracking initialCode={trackingCode} /></div>;
  } else screen = <Home />;

  return <>
    {user !== undefined && (screen.type === Portal ? screen
      : <PublicLayout user={user} path={path} motion={motion}>{screen}</PublicLayout>)}
    {boot && <BootScreen ready={user !== undefined} onFinished={() => setBoot(false)}><Brand /></BootScreen>}
  </>;
}
