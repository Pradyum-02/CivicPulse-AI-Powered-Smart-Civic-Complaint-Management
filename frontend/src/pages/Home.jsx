import { ArrowRight, Camera, CheckCircle2, ClipboardCheck, ClipboardList, Home as HomeIcon, MapPin, Navigation, Plus, RefreshCw, Smartphone, UserRound, Users, Wrench } from 'lucide-react';
import { Brand } from '../components';
import { MobileNav, Park } from '../components/CivicUI';
import { portalPath } from '../utils/portal';

export function PublicLayout({ user, path, motion, children }) {
  const account = user ? portalPath[user.role] : '/login';
  return <div className="public-layout">
    <header className="public-header"><div className="public-shell">
      <a href="/" className="public-brand" aria-label="CivicPulse home"><Brand /></a>
      <nav aria-label="Public navigation">
        <a href="/" aria-current={path === '/' ? 'page' : undefined}>Home</a>
        <a className="desktop-public-link" href="/report" aria-current={path === '/report' ? 'page' : undefined}>Report Issue</a>
        <a className="desktop-public-link" href="/track" aria-current={path === '/track' ? 'page' : undefined}>Track Complaint</a>
        <a href="/#about">About</a><a href="/#help">Help</a>
      </nav>
      <div className="public-account">{user
        ? <a className="button secondary" href={account}><UserRound size={16} /> My portal</a>
        : <><a className="button secondary" href="/login"><UserRound size={16} /> Log In</a>
          <a className="button primary" href="/register">Sign Up</a></>}</div>
    </div></header>
    <main key={path} className="route-view" data-motion={motion} tabIndex={-1}>{children}</main>
    <footer className="public-footer"><div className="public-shell">
      <span>CivicPulse</span><a href="/admin/login">Administrator sign in</a>
    </div></footer>
    <MobileNav current={path === '/register' || path === '/admin/login' ? account : path} links={[
      { href: '/', name: 'Home', Icon: HomeIcon }, { href: '/report', name: 'Report', Icon: Plus },
      { href: '/track', name: 'Track', Icon: MapPin }, { href: account, name: 'Account', Icon: UserRound },
    ]} />
  </div>;
}

const quick = [
  { title: 'Report as Guest', href: '/report', Icon: ClipboardList, text: 'Quickly submit an issue without an account.' },
  { title: 'Track Complaint', href: '/track', Icon: MapPin, text: 'Check the status of a submitted issue.' },
  { title: 'Sign In / Create Account', href: '/login', Icon: UserRound, text: 'Save reports, get updates, and stay informed.' },
];
const features = [
  { title: 'Report City Issues', Icon: Wrench, text: 'Flag problems like potholes, waste, and drainage issues.' },
  { title: 'Track Progress', Icon: RefreshCw, text: 'Follow your complaint from report to resolution.' },
  { title: 'See the Impact', Icon: CheckCircle2, text: 'Review completed work and how your reports improve the city.' },
  { title: 'Build a Better City', Icon: Users, text: 'Work with your neighbors and the teams that maintain your city.' },
];
const steps = [
  { title: 'Report', Icon: Smartphone, text: 'Submit an issue with a photo, location, and details.' },
  { title: 'Track', Icon: ClipboardCheck, text: 'Follow status updates as your complaint progresses.' },
  { title: 'Resolved', Icon: CheckCircle2, text: 'Review the repair and confirm when the issue is resolved.' },
];

export function Home() {
  return <div className="public-home">
    <section className="public-hero"><div className="public-shell hero-inner">
      <div className="public-hero-copy">
        <p className="hero-badge"><Wrench size={17} /> Public Works Department</p>
        <h1>Your City.<br /> Your Voice.</h1>
        <p className="hero-description">Report civic issues in your neighborhood and track their resolution from submission to completion.</p>
        <div className="public-hero-actions">
          <a href="/report" className="button primary"><Plus size={21} /> Report an Issue</a>
          <a href="/track" className="button secondary"><Navigation size={19} /> Track Complaint</a>
        </div>
        
      </div>
      <Park />
    </div></section>
    <div className="public-shell home-sections">
      <section className="public-quick" id="about"><h2>What You Can Do with CivicPulse</h2>
        <div className="public-grid feature-grid">{features.map(({ title, Icon, text }) => <article className="quick-card" key={title}>
          <span className="section-icon"><Icon size={24} /></span><h3>{title}</h3><p>{text}</p>
        </article>)}</div>
        <div className="public-grid mobile-quick">{quick.map(({ title, href, Icon, text }) => <a className="quick-card" key={href} href={href}>
          <span className="section-icon"><Icon size={23} /></span><h3>{title}</h3><p>{text}</p>
          <span className="quick-arrow"><ArrowRight size={17} /></span>
        </a>)}</div>
      </section>
      <section className="public-steps" id="help"><h2>How It Works</h2>
        <p>A simple way to report issues and get them solved.</p>
        <ol className="public-grid">{steps.map(({ title, Icon, text }, index) => <li key={title}>
          <span className="step-icon"><Icon size={42} strokeWidth={1.7} /><b>{index + 1}</b></span>
          <div><h3>{title}</h3><p>{text}</p></div>
        </li>)}</ol>
      </section>
      <section className="home-cta"><Park /><div><h2>See a problem in your neighborhood?</h2>
        <p>Report it today and help keep our city moving forward.</p></div>
        <a className="button white" href="/report"><Camera size={18} /> Report an Issue</a>
      </section>
    </div>
  </div>;
}
