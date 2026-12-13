/* A short, non-blocking firework burst. Saved progress belongs to the page. */
(() => {
  'use strict';
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let active = null;
  function hide() {
    if (!active) return;
    cancelAnimationFrame(active.frame);
    active.canvas.remove();
    active = null;
  }
  function show({ whole, anchor }) {
    hide();
    if (reducedMotion.matches) return;
    const canvas = document.createElement('canvas');
    canvas.className = 'learning-fireworks';
    canvas.setAttribute('aria-hidden', 'true');
    canvas.setAttribute('popover', 'manual');
    const width = window.innerWidth, height = window.innerHeight;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = width * ratio;
    canvas.height = height * ratio;
    (document.querySelector('dialog[open]') || document.body).append(canvas);
    if (typeof canvas.showPopover === 'function') canvas.showPopover();
    const context = canvas.getContext('2d');
    if (!context) { canvas.remove(); return; }
    context.scale(ratio, ratio);
    const box = anchor?.getBoundingClientRect();
    const x = whole ? width * 0.5 : Math.max(55, Math.min(width - 55, box ? box.x + box.width / 2 : width / 2));
    const y = whole ? height * 0.45 : Math.max(70, Math.min(height - 100, box ? box.y : height * 0.4));
    const tokens = getComputedStyle(document.documentElement);
    const colors = [tokens.getPropertyValue('--primary-default').trim() || '#233C96', '#86CDA5', '#F5CA7A', '#FFF4D7', '#99B4F0'];
    const bursts = whole
      ? [
          { x: x - Math.min(185, width * 0.28), y: y - 40, delay: 0 },
          { x: x + Math.min(185, width * 0.28), y: y - 40, delay: 140 },
          { x, y: Math.max(85, y - 140), delay: 260 },
        ]
      : [{ x, y: y - 20, delay: 0 }];
    const particles = bursts.flatMap((burst, index) => Array.from({ length: whole ? 44 : 30 }, (_, i) => {
      const angle = Math.PI * 2 * i / (whole ? 44 : 30);
      const speed = 65 + Math.random() * (whole ? 95 : 60);
      return { ...burst, vx: Math.cos(angle) * speed, vy: Math.sin(angle) * speed,
        color: colors[(i + index) % colors.length], size: 1 + Math.random() * 1.2 };
    }));
    const state = { canvas, frame: 0 };
    active = state;
    const start = performance.now();
    function draw(now) {
      const elapsed = now - start;
      if (elapsed > (whole ? 1550 : 1100)) { hide(); return; }
      context.clearRect(0, 0, width, height);
      context.globalCompositeOperation = 'lighter';
      for (const p of particles) {
        const t = (elapsed - p.delay) / 1000;
        if (t < 0 || t > 1.1) continue;
        const travel = (1 - Math.exp(-2.8 * t)) / 2.8;
        const px = p.x + p.vx * travel * 2.8, py = p.y + p.vy * travel * 2.8 + t * t * 62;
        const tail = Math.max(0, travel - .025);
        context.globalAlpha = Math.pow(1 - t / 1.1, 1.5);
        context.strokeStyle = p.color;
        context.lineWidth = p.size;
        context.lineCap = 'round';
        context.beginPath();
        context.moveTo(p.x + p.vx * tail * 2.8, p.y + p.vy * tail * 2.8 + t * t * 62);
        context.lineTo(px, py);
        context.stroke();
        context.fillStyle = p.color;
        context.beginPath();
        context.arc(px, py, p.size, 0, Math.PI * 2);
        context.fill();
      }
      state.frame = requestAnimationFrame(draw);
    }
    state.frame = requestAnimationFrame(draw);
  }
  reducedMotion.addEventListener('change', () => { if (reducedMotion.matches) hide(); });
  document.addEventListener('close', event => { if (active && event.target.contains(active.canvas)) hide(); }, true);
  window.addEventListener('resize', hide);
  window.addEventListener('pagehide', hide);
  window.LearningCelebration = Object.freeze({ show, hide });
})();
