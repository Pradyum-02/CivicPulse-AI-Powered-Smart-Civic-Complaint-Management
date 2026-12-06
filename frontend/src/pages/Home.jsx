import { ArrowRight, Camera, ChevronRight, CircleCheck, ClipboardList, MapPin, Plus, Radar, Route, UserRound } from 'lucide-react';
import { Brand } from '../components';
import { portalPath } from '../utils/portal';

export function PublicLayout({ user, children }) {
  return <div className="public-layout">
    <header className="public-header"><div className="public-shell">
      <a href="/" className="public-brand" aria-label="CivicPulse home"><Brand /></a>
      <nav aria-label="Public navigation">
        <a className="public-track-link" href="/track">Track complaint</a>
        {user ? <a className="button secondary" href={portalPath[user.role]}>My portal</a>
          : <a className="button secondary" href="/login"><UserRound size={17} /> Sign in</a>}
      </nav>
    </div></header>
    <main>{children}</main>
    <footer className="public-footer"><div className="public-shell">
      <span>CivicPulse</span><a href="/admin/login">Administrator sign in</a>
    </div></footer>
  </div>;
}

const quick = [
  { title: 'Report as Guest', href: '/report', Icon: Camera, text: 'Send a photo and location without signing in.' },
  { title: 'Track Complaint', href: '/track', Icon: Radar, text: 'Follow progress using your tracking number.' },
  { title: 'Sign In / Create Account', href: '/login', Icon: UserRound, text: 'Manage your complaints in one place.' },
];
const steps = [
  { title: 'Capture the issue.', Icon: Camera },
  { title: 'We assign the right department.', Icon: Route },
  { title: 'Track until it is resolved.', Icon: CircleCheck },
];

export function Home() {
  return <div className="public-shell public-home">
    <section className="public-hero">
      <div className="public-hero-copy">
        <h1>Your City.<br /><span>Your Voice.</span></h1>
        <p>Report civic issues and track their resolution in one place.</p>
        <div className="public-hero-actions">
          <a href="/report" className="button primary"><Plus size={20} /> Report an Issue</a>
          <a href="/track" className="button secondary">Track Complaint <ArrowRight size={18} /></a>
        </div>
      </div>
      <div className="hero-graphic" aria-hidden="true">
        <span className="graphic-path path-one" /><span className="graphic-path path-two" />
        <span className="graphic-control graph-report"><ClipboardList size={28} /></span>
        <span className="graphic-center"><MapPin strokeWidth={1.75} /></span>
        <span className="graphic-control graph-check"><CircleCheck size={28} /></span>
      </div>
    </section>
    <section className="public-quick"><h2>Quick actions</h2><div className="public-grid">
      {quick.map(({ title, href, Icon, text }) => <a className="quick-card" key={href} href={href}>
        <span className="section-icon"><Icon size={22} /></span>
        <span><strong>{title}</strong><small>{text}</small></span><ChevronRight className="quick-arrow" size={19} />
      </a>)}
    </div></section>
    <section className="public-steps"><h2>How it works</h2><ol className="public-grid">
      {steps.map(({ title, Icon }) => <li key={title}><span className="section-icon"><Icon size={21} /></span>{title}</li>)}
    </ol></section>
  </div>;
}
