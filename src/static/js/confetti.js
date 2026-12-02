/* Лёгкое конфетти без библиотек: window.tableConfetti(canvas, durationMs) */
(() => {
  window.tableConfetti = (canvas, duration = 2600) => {
    if (!canvas || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const ctx = canvas.getContext('2d');
    const resize = () => { canvas.width = innerWidth * devicePixelRatio; canvas.height = innerHeight * devicePixelRatio; };
    resize();
    canvas.style.display = 'block';
    const colors = ['#c79c66', '#2f6b4f', '#f3d9b1', '#8c6a43', '#e8d5ff', '#ffffff'];
    const parts = Array.from({length: 160}, () => ({
      x: Math.random() * canvas.width, y: -20 - Math.random() * canvas.height * 0.4,
      w: 6 + Math.random() * 8, h: 8 + Math.random() * 10, vx: (Math.random() - 0.5) * 4,
      vy: 3 + Math.random() * 5, r: Math.random() * Math.PI, vr: (Math.random() - 0.5) * 0.3,
      c: colors[Math.floor(Math.random() * colors.length)]
    }));
    const start = performance.now();
    (function frame(t) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      parts.forEach(p => {
        p.x += p.vx * devicePixelRatio; p.y += p.vy * devicePixelRatio; p.r += p.vr; p.vy += 0.05;
        ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.r); ctx.fillStyle = p.c;
        ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h); ctx.restore();
      });
      if (t - start < duration) requestAnimationFrame(frame);
      else { ctx.clearRect(0, 0, canvas.width, canvas.height); canvas.style.display = 'none'; }
    })(start);
  };
})();
