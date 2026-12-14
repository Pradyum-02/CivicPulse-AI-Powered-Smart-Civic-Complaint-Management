// A slow response cannot overlap the next tick. Resume immediately on return.
export function pollVisible(load, period, delay = 0) {
  let timer;
  let stopped = false;
  let pending = false;
  async function tick() {
    if (stopped || document.hidden || pending) return;
    pending = true;
    try {
      await load();
    } finally {
      pending = false;
      if (!stopped && !document.hidden) timer = window.setTimeout(tick, period);
    }
  }
  function visibility() {
    window.clearTimeout(timer);
    if (!document.hidden) tick();
  }
  document.addEventListener('visibilitychange', visibility);
  timer = window.setTimeout(tick, delay);
  return () => {
    stopped = true;
    window.clearTimeout(timer);
    document.removeEventListener('visibilitychange', visibility);
  };
}

export function updateIfChanged(setter, next) {
  setter(previous => JSON.stringify(previous) === JSON.stringify(next) ? previous : next);
}
