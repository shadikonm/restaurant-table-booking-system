/* Страница оплаты: QR с телефона (опрос статуса), разделение депозита, тестовая карта. */
(() => {
  const body = document.body;
  const stateUrl = body.dataset.stateUrl, splitUrl = body.dataset.splitUrl;
  const $ = id => document.getElementById(id);
  const fmt = n => Number(n).toLocaleString('ru-RU').replace(/,/g, ' ');
  const STATUS = {pending: ['Ожидает', 'wait'], scanned: ['QR отсканирован 📱', 'scan'], paid: ['Оплачено ✓', 'paid'],
                  declined: ['Отклонено', 'decl']};
  let urls = '', parts = 1, finished = false, seconds = body.dataset.seconds ? Number(body.dataset.seconds) : null;
  let lastStatuses = '';

  // ---------- вкладки ----------
  document.querySelectorAll('.p2-tabs button').forEach(b => b.addEventListener('click', () => {
    document.querySelectorAll('.p2-tabs button').forEach(x => { x.classList.toggle('active', x === b); x.setAttribute('aria-selected', x === b); });
    $('panel-qr').hidden = b.dataset.tab !== 'qr';
    $('panel-card').hidden = b.dataset.tab !== 'card';
  }));

  // ---------- таймер ----------
  const total = 15 * 60;
  function tick() {
    if (seconds === null || finished) return;
    $('timer').hidden = false;
    const m = Math.floor(seconds / 60), s = seconds % 60;
    $('timerText').textContent = `${m}:${String(s).padStart(2, '0')}`;
    const circ = 2 * Math.PI * 19;
    $('timerBar').style.strokeDasharray = circ;
    $('timerBar').style.strokeDashoffset = circ * (1 - Math.max(0, seconds) / total);
    $('timer').classList.toggle('low', seconds < 120);
    if (seconds <= 0) { expired(); return; }
    seconds -= 1;
  }
  setInterval(tick, 1000); tick();

  function expired() {
    finished = true;
    document.querySelector('.p2-tabs').hidden = true;
    $('panel-qr').hidden = true; $('panel-card').hidden = true; $('expiredBox').hidden = false; $('timer').hidden = true;
  }

  // ---------- QR и статусы ----------
  function renderChips(max) {
    const box = $('splitChips');
    if (box.childElementCount === max) { box.querySelectorAll('button').forEach(b => b.classList.toggle('active', Number(b.dataset.n) === parts)); return; }
    box.innerHTML = '';
    for (let n = 1; n <= max; n++) {
      const b = document.createElement('button');
      b.type = 'button'; b.dataset.n = n; b.className = n === parts ? 'active' : '';
      b.textContent = n === 1 ? 'Плачу один' : `Делим на ${n}`;
      b.addEventListener('click', () => split(n));
      box.appendChild(b);
    }
  }
  function render(st, withQr) {
    parts = st.parts.length ? st.parts[0].of : 1;
    renderChips(st.max_parts);
    $('progressBar').style.width = `${Math.min(100, st.paid / st.amount * 100)}%`;
    $('progressText').textContent = `Оплачено ${fmt(st.paid)} из ${fmt(st.amount)} ₸`;
    const grid = $('qrGrid');
    if (withQr) {
      grid.innerHTML = '';
      st.parts.forEach(p => {
        const card = document.createElement('div');
        card.className = 'p2-qr'; card.dataset.no = p.no;
        card.innerHTML = `<div class="qr-box">${p.qr || '<div class="qr-paid">✓</div>'}</div>
          <div class="qr-meta"><b>${p.of > 1 ? `Гость ${p.no} из ${p.of}` : 'Весь депозит'}</b><span>${fmt(p.amount)} ₸</span></div>
          <span class="badge"></span>`;
        grid.appendChild(card);
      });
      const first = st.parts.find(p => p.status !== 'paid');
      ['localLink', 'localLink2'].forEach(id => { if (first) $(id).href = first.local_url; });
      $('lanWarn').hidden = st.phone_reachable;
    }
    st.parts.forEach(p => {
      const card = grid.querySelector(`.p2-qr[data-no="${p.no}"]`);
      if (!card) return;
      const [label, cls] = STATUS[p.status] || [p.status, 'wait'];
      card.className = `p2-qr st-${cls}`;
      card.querySelector('.badge').textContent = label;
      if (p.status === 'paid') card.querySelector('.qr-box').innerHTML = '<div class="qr-paid">✓</div>';
    });
    const sig = st.parts.map(p => p.status).join();
    if (sig !== lastStatuses && st.parts.some(p => p.status === 'scanned')) navigator.vibrate?.(40);
    lastStatuses = sig;
    if (st.seconds_left !== null && st.seconds_left !== undefined) seconds = st.seconds_left;
  }
  async function load(withQr) {
    const r = await fetch(`${stateUrl}?qr=${withQr ? 1 : 0}`, {cache: 'no-store'});
    if (!r.ok) return null;
    return r.json();
  }
  async function poll() {
    if (finished) return;
    try {
      let st = await load(false);
      if (!st) return;
      if (st.payment_status === 'paid') return paid(st);
      if (st.status === 'cancelled') return expired();
      const sig = st.parts.map(p => p.url).join();
      if (sig !== urls) { st = await load(true); urls = sig; render(st, true); } else render(st, false);
    } catch (e) { /* сеть моргнула — следующий опрос */ }
  }
  async function split(n) {
    if (n === parts) return;
    const r = await fetch(splitUrl, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({parts: n})});
    const st = await r.json();
    if (!r.ok) { alert(st.message || 'Не удалось разделить депозит'); return; }
    urls = st.parts.map(p => p.url).join();
    render(st, true);
  }
  function paid(st) {
    if (finished) return;
    finished = true;
    $('paidOverlay').hidden = false;
    $('paidText').textContent = st && st.parts.length > 1 ? `Все ${st.parts.length} гостя оплатили свои части. Открываем чек…` : 'Бронь подтверждена. Открываем чек…';
    window.tableConfetti?.($('confetti'));
    navigator.vibrate?.([60, 40, 120]);
    setTimeout(() => { location.href = st.success_url; }, 2400);
  }
  (async () => { const st = await load(true); if (!st) return; if (st.payment_status === 'paid') return paid(st);
    if (st.status === 'cancelled') return expired(); urls = st.parts.map(p => p.url).join(); render(st, true); })();
  setInterval(poll, 1500);

  // ---------- тестовая карта ----------
  const num = $('cardNumber'), exp = $('cardExpiry'), cvv = $('cardCvv'), name = $('cardName'), err = $('cardError');
  const luhn = d => { let s = 0; [...d].reverse().forEach((c, i) => { let v = +c; if (i % 2) { v *= 2; if (v > 9) v -= 9; } s += v; }); return s % 10 === 0; };
  const brand = d => /^4/.test(d) ? 'VISA' : /^(5[1-5]|2[2-7])/.test(d) ? 'Mastercard' : /^3[47]/.test(d) ? 'AMEX' : 'TEST';
  num.addEventListener('input', () => {
    const d = num.value.replace(/\D/g, '').slice(0, 16);
    num.value = d.replace(/(.{4})/g, '$1 ').trim();
    $('cardNumView').textContent = (d + '•'.repeat(16 - d.length)).replace(/(.{4})/g, '$1 ').trim();
    $('cardBrand').textContent = brand(d);
    $('cardVisual').dataset.brand = brand(d).toLowerCase();
  });
  exp.addEventListener('input', () => {
    let d = exp.value.replace(/\D/g, '').slice(0, 4);
    if (d.length > 2) d = d.slice(0, 2) + '/' + d.slice(2);
    exp.value = d; $('cardExpView').textContent = d || 'MM/YY';
  });
  cvv.addEventListener('input', () => { cvv.value = cvv.value.replace(/\D/g, '').slice(0, 3); });
  cvv.addEventListener('focus', () => $('cardVisual').classList.add('flip'));
  cvv.addEventListener('blur', () => $('cardVisual').classList.remove('flip'));
  name.addEventListener('input', () => { $('cardNameView').textContent = name.value.toUpperCase() || 'ИМЯ ФАМИЛИЯ'; });
  function showErr(m) { err.textContent = m; err.hidden = false; $('cardForm').classList.remove('shake'); void $('cardForm').offsetWidth; $('cardForm').classList.add('shake'); }
  $('cardForm').addEventListener('submit', e => {
    e.preventDefault(); err.hidden = true;
    const d = num.value.replace(/\D/g, '');
    const [mm, yy] = exp.value.split('/').map(Number);
    const expOk = mm >= 1 && mm <= 12 && yy >= 0 && new Date(2000 + yy, mm, 1) > new Date();
    if (d.length < 16 || !luhn(d)) return showErr('Номер карты введён с ошибкой — проверьте цифры.');
    if (!expOk) return showErr('Срок действия карты истёк или введён неверно.');
    if (cvv.value.length !== 3) return showErr('Введите 3 цифры CVC.');
    if (d !== '4242424242424242' && d !== '4000000000000002') {
      num.value = ''; num.dispatchEvent(new Event('input'));
      return showErr('Похоже на настоящую карту. В демо принимаются только тестовые карты — номер стёрт и никуда не отправлен.');
    }
    const btn = $('cardPay'); btn.disabled = true; btn.classList.add('loading'); btn.textContent = 'Связываемся с банком…';
    setTimeout(() => {
      if (d === '4000000000000002') {
        btn.disabled = false; btn.classList.remove('loading'); btn.textContent = btn.dataset.label || 'Оплатить';
        return showErr('Банк отклонил оплату: недостаточно средств (демо-сценарий). Попробуйте другую карту или QR.');
      }
      $('demoCardConfirmed').value = 'yes';
      HTMLFormElement.prototype.submit.call($('cardForm'));
    }, 1400);
  });
  $('cardPay').dataset.label = $('cardPay').textContent;
})();
