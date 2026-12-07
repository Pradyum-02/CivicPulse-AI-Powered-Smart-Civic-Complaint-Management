import { useCallback, useEffect, useRef, useState } from 'react';
import { flushSync } from 'react-dom';

const publicTabs = ['/', '/report', '/track', '/login', '/register', '/admin/login'];
const appPaths = new Set([...publicTabs, '/portal', '/citizen', '/worker', '/admin']);

function currentRoute() {
  return {
    path: window.location.pathname.replace(/\/$/, '') || '/',
    hash: window.location.hash,
    index: window.history.state?.civicPulseIndex ?? 0,
  };
}

function direction(from, to) {
  if (from.path === to.path) {
    if (to.hash.startsWith('#report/')) return 'detail';
    if (from.hash.startsWith('#report/')) return 'back';
  }
  if (publicTabs.includes(from.path) && publicTabs.includes(to.path)) {
    return publicTabs.indexOf(to.path) < publicTabs.indexOf(from.path) ? 'back' : 'forward';
  }
  return 'enter';
}

export function useNavigation() {
  const [location, setLocation] = useState(currentRoute);
  const latest = useRef(location);
  const animation = useRef(null);

  const update = useCallback((next, motion, scroll) => {
    const previous = latest.current;
    latest.current = next;
    const anchor = next.path === '/' && ['#about', '#help'].includes(next.hash);
    const homeSection = next.path === '/' && previous.path === '/'
      && [previous.hash, next.hash].every((hash) => ['', '#about', '#help'].includes(hash));
    animation.current?.skipTransition();
    const render = () => {
      if (latest.current !== next) return;
      const focus = document.querySelector('.route-view')?.contains(document.activeElement);
      flushSync(() => setLocation({ ...next, motion: homeSection ? undefined : motion }));
      if (anchor) document.getElementById(next.hash.slice(1))?.scrollIntoView();
      else if (scroll) window.scrollTo(0, 0);
      if (focus && !homeSection) document.querySelector('.route-view')?.focus({ preventScroll: true });
    };

    // Snapshot the old content while keeping the live navigation outside the transition.
    if (!homeSection && document.startViewTransition
      && window.CSS.supports('selector(:active-view-transition-type(forward))')
      && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      animation.current = document.startViewTransition({ update: render, types: [motion] });
      animation.current.ready.catch(() => {});
    } else render();
  }, []);

  const navigate = useCallback((path, hash = '', motion) => {
    const previous = latest.current;
    if (path === previous.path && hash === previous.hash) {
      if (path === '/' && hash) document.getElementById(hash.slice(1))?.scrollIntoView();
      return;
    }
    const next = { path, hash, index: previous.index + 1 };
    window.history.pushState({ civicPulseIndex: next.index }, '', path + hash);
    update(next, motion ?? direction(previous, next), true);
  }, [update]);

  useEffect(() => {
    const pop = () => {
      const next = currentRoute();
      const previous = latest.current;
      // Traversing a workspace tab can emit both popstate and hashchange.
      if (next.path === previous.path && next.hash === previous.hash) return;
      const motion = next.index < previous.index ? 'back'
        : next.hash.startsWith('#report/') ? 'detail' : 'forward';
      update(next, motion, false);
    };
    const follow = (event) => {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey
        || event.altKey || event.shiftKey) return;
      const link = event.target.closest?.('#root a[href]');
      if (!link || link.target || link.hasAttribute('download')) return;
      const url = new URL(link.href);
      const path = url.pathname.replace(/\/$/, '') || '/';
      if (url.origin !== window.location.origin || url.search || !appPaths.has(path)) return;
      event.preventDefault();
      navigate(path, url.hash);
    };
    window.addEventListener('popstate', pop);
    window.addEventListener('hashchange', pop);
    document.addEventListener('click', follow);
    return () => {
      window.removeEventListener('popstate', pop);
      window.removeEventListener('hashchange', pop);
      document.removeEventListener('click', follow);
    };
  }, [navigate, update]);

  return { location, navigate };
}
