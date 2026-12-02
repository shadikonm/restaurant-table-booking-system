/* TABLE Pay на телефоне: подтверждение оплаты своей части депозита. */
(() => {
  const body = document.body, $ = id => document.getElementById(id);
  const btn = $('payBtn');
  let seconds = body.dataset.seconds ? Number(body.dataset.seconds) : null;
  if (seconds !== null && $('tpTimer')) {
    $('tpTimer').hidden = false;
    setInterval(() => {
      if (seconds <= 0) { fail('Время вышло', 'Время на оплату истекло, стол освобождён.'); return; }
      seconds -= 1;
      $('tpLeft').textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
    }, 1000);
  }
  function show(id) { document.querySelectorAll('.tp-screen').forEach(s => s.classList.toggle('show', s.id === id)); }
  function fail(title, text) { $('failTitle').textContent = title; $('failText').textContent = text; show('failScreen'); }
  if (!btn) return;
  btn.addEventListener('click', async () => {
    btn.disabled = true; btn.classList.add('loading');
    btn.querySelector('span').textContent = 'Подтверждаем…';
    const method = document.querySelector('input[name="m"]:checked')?.value || 'card';
    await new Promise(r => setTimeout(r, 1100));
    try {
      const r = await fetch(body.dataset.confirm, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({method})});
      const data = await r.json();
      if (!r.ok || !data.success) return fail('Оплата не прошла', data.message || 'Попробуйте ещё раз.');
      $('receiptNo').textContent = data.receipt;
      if (data.paid !== undefined && data.paid < data.amount) {
        $('doneNote').textContent = `Ваша часть оплачена. Всего внесено ${data.paid.toLocaleString('ru-RU')} из ${data.amount.toLocaleString('ru-RU')} ₸ — ждём остальных гостей.`;
      }
      show('doneScreen');
      navigator.vibrate?.([60, 40, 140]);
    } catch (e) {
      fail('Нет связи', 'Проверьте, что телефон подключён к той же Wi-Fi сети, что и компьютер.');
    }
  });
  $('declineBtn').addEventListener('click', async () => {
    await fetch(body.dataset.decline, {method: 'POST'}).catch(() => null);
    fail('Оплата отменена', 'Вы отказались от оплаты. На компьютере появился новый QR для этой части.');
  });
})();
