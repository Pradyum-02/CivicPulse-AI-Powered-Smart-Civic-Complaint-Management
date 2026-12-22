// A slow response cannot overlap the next tick. Resume immediately on return.
/**
 * @param {() => Promise<unknown>} load
 * @param {number} period
 */
export function pollVisible(load, period, delay = 0) {
  /** @type {number | undefined} */
  let timer;
  let stopped = false;
  let pending = false;
  let lastActivity = Date.now();
  const events = ['pointerdown', 'keydown', 'scroll', 'pointermove'];
  function activity() {
    const idle = Date.now() - lastActivity >= 120000;
    lastActivity = Date.now();
    if (idle && !pending && !document.hidden) {
      window.clearTimeout(timer);
      tick();
    }
  }
  async function tick() {
    if (stopped || document.hidden || pending) return;
    pending = true;
    try {
      await load();
    } finally {
      pending = false;
      if (!stopped && !document.hidden) {
        // Keep unattended wallboards current, resume normal updates on input.
        const idle = Date.now() - lastActivity >= 120000;
        timer = window.setTimeout(tick, idle ? 120000 : period);
      }
    }
  }
  function visibility() {
    window.clearTimeout(timer);
    if (!document.hidden) {
      lastActivity = Date.now();
      tick();
    }
  }
  events.forEach(event => document.addEventListener(event, activity, true));
  document.addEventListener('visibilitychange', visibility);
  timer = window.setTimeout(tick, delay);
  return () => {
    stopped = true;
    window.clearTimeout(timer);
    events.forEach(event => document.removeEventListener(event, activity, true));
    document.removeEventListener('visibilitychange', visibility);
  };
}

/**
 * @template T
 * @param {(update: (previous: T) => T) => void} setter
 * @param {T} next
 */
export function updateIfChanged(setter, next) {
  setter(previous => JSON.stringify(previous) === JSON.stringify(next) ? previous : next);
}
