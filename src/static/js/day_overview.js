/* «Пульс дня»: сколько столов свободно в каждый слот выбранного дня. Клик по столбику выбирает время. */
(() => {
  const box = document.getElementById('dayPulse');
  const date = document.getElementById('date'), guests = document.getElementById('guests'), time = document.getElementById('time');
  if (!box || !date || !guests || !time) return;
  const bars = document.getElementById('dpBars'), best = document.getElementById('dpBest');
  const lang = () => { try { return localStorage.getItem('table-language') || 'ru'; } catch { return 'ru'; } };
  const T = {ru: ['Свободнее всего', 'В этот день мест уже нет', 'стол', 'свободно', 'Весь день свободно — выбирайте любое время'],
             kk: ['Ең бос уақыт', 'Бұл күні орын жоқ', 'үстел', 'бос', 'Күні бойы бос — кез келген уақытты таңдаңыз'],
             en: ['Least busy', 'No free tables that day', 'tables', 'free', 'Free all day — pick any time']};
  let timer;
  async function load() {
    if (!date.value) { box.hidden = true; return; }
    const r = await fetch(`/api/day-overview?date=${encodeURIComponent(date.value)}&guests=${encodeURIComponent(guests.value)}`).catch(() => null);
    if (!r || !r.ok) { box.hidden = true; return; }
    const d = await r.json();
    const t = T[lang()] || T.ru;
    const max = Math.max(1, d.suitable);
    bars.innerHTML = '';
    d.slots.forEach(s => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = (s.past ? 'past ' : '') + (s.free ? '' : 'none ') + (time.value === s.time ? 'sel' : '');
      b.disabled = s.past;
      b.title = `${s.time}: ${s.free} ${t[2]} ${t[3]}`;
      b.setAttribute('aria-label', b.title);
      b.innerHTML = `<i style="height:${Math.max(4, s.free / max * 100)}%"></i><small>${s.time.endsWith(':00') ? s.time.slice(0, 2) : ''}</small>`;
      b.addEventListener('click', () => {
        time.value = s.time;
        time.dispatchEvent(new Event('change', {bubbles: true}));
        bars.querySelectorAll('button').forEach(x => x.classList.toggle('sel', x === b));
      });
      bars.appendChild(b);
    });
    const open = d.slots.filter(s => !s.past);
    const allFree = open.length && open.every(s => s.free === d.suitable);
    best.textContent = !d.best.length ? t[1] : allFree ? t[4] : `${t[0]}: ${d.best.join(', ')}`;
    box.hidden = false;
  }
  const later = () => { clearTimeout(timer); timer = setTimeout(load, 200); };
  [date, guests].forEach(el => el.addEventListener('change', later));
  time.addEventListener('change', () => bars.querySelectorAll('button').forEach(b => b.classList.toggle('sel', b.title.startsWith(time.value + ':'))));
  window.addEventListener('table-language-change', later);
  later();
})();

/* Живой индикатор в шапке: сколько столов свободно на ближайшее время сегодня. */
(async () => {
  const chip = document.getElementById('liveChip');
  if (!chip) return;
  const today = new Date(); const iso = new Date(today.getTime() - today.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const lang = (() => { try { return localStorage.getItem('table-language') || 'ru'; } catch { return 'ru'; } })();
  const r = await fetch(`/api/day-overview?date=${iso}&guests=2`).catch(() => null);
  if (!r || !r.ok) return;
  const d = await r.json();
  const next = d.slots.find(s => !s.past);
  const W = {ru: [`свободно сегодня в ${next?.time}`, 'на сегодня приём броней закрыт'],
             kk: [`бүгін ${next?.time}-де бос`, 'бүгінге брондау жабық'], en: [`free today at ${next?.time}`, 'no more bookings today']}[lang] || [];
  document.getElementById('liveFree').textContent = next ? `${next.free} из ${d.suitable}`.replace('из', lang === 'en' ? 'of' : lang === 'kk' ? '/' : 'из') : '';
  document.getElementById('liveText').textContent = next ? W[0] : W[1];
  chip.hidden = false;
})();
