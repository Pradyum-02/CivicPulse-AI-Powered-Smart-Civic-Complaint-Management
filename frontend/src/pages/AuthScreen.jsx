import { useState } from 'react';
import { ArrowRight, ShieldCheck, UserRound } from 'lucide-react';
import { Notice } from '../components';
import { post } from '../services/api';

export default function AuthScreen({ mode, notice, onAuth }) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const admin = mode === 'admin', register = mode === 'register';
  async function submit(event) {
    event.preventDefault();
    setError(''); setBusy(true);
    try {
      const path = admin ? '/auth/admin/login' : `/auth/${mode}`;
      onAuth(await post(path, Object.fromEntries(new FormData(event.currentTarget))));
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return <div className="public-page public-auth"><section className="card auth-card">
    <div className="section-icon">{admin ? <ShieldCheck size={23} /> : <UserRound size={22} />}</div>
    <h1>{admin ? 'Administrator sign in' : register ? 'Create a citizen account' : 'Sign in to CivicPulse'}</h1>
    <p className="muted">{admin ? 'Access complaint review, assignment and administration.'
      : register ? 'Create an account to report and track local issues.' : 'Sign in with your email or CivicPulse login ID.'}</p>
    <Notice>{notice}</Notice>
    <form className="auth-form" onSubmit={submit}>
      {register && <label>Full name<input name="name" minLength={2} maxLength={100} autoComplete="name" required /></label>}
      {register && <label>Mobile number (optional)<input name="phone" type="tel" autoComplete="tel" maxLength={30} /></label>}
      <label>{admin ? 'Administrator email or login ID' : register ? 'Login ID' : 'Email or login ID'}
        <input name={admin ? 'email' : 'login_id'} autoComplete="username" minLength={3} maxLength={register ? 64 : 254} required />
      </label>
      <label>Password<input name="password" type="password" minLength={register ? 10 : 1} maxLength={128}
        autoComplete={register ? 'new-password' : 'current-password'} required /></label>
      <Notice>{error}</Notice>
      <button className="button primary" disabled={busy}>{busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'}
        <ArrowRight size={18} /></button>
    </form>
    <div className="auth-switch">{admin ? <a className="text-button" href="/login">General sign in</a>
      : register ? <>Already registered? <a className="text-button" href="/login">Sign in</a></>
      : <>New to CivicPulse? <a className="text-button" href="/register">Create an account</a></>}</div>
  </section></div>;
}
