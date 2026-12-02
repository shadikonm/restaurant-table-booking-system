(() => {
  const rid = document.body.dataset.rid;
  const key = `table-confetti-${rid}`;
  let seen = null;
  try { seen = sessionStorage.getItem(key); sessionStorage.setItem(key, '1'); } catch { seen = null; }
  if (!seen) window.addEventListener('load', () => window.tableConfetti?.(document.getElementById('confetti')));
  document.getElementById('printBtn').addEventListener('click', () => window.print());
  document.getElementById('shareBtn').addEventListener('click', async () => {
    const text = document.querySelector('.s2-hero p').textContent;
    if (navigator.share) { try { await navigator.share({title: 'Ужин в TABLE', text}); } catch { /* закрыли окно */ } return; }
    try { await navigator.clipboard.writeText(`Ужин в TABLE: ${text}`); document.getElementById('shareBtn').textContent = '✓ Текст скопирован'; }
    catch { alert(text); }
  });
})();
