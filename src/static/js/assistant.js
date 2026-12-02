/* Помощник TABLE: диалог с сервером /api/assistant/chat, подсказки-кнопки, RU/KK/EN. */
(() => {
  const token = document.querySelector('meta[name="csrf-token"]')?.content || '';
  const copy = {
    ru: {toggle: 'Помощник', title: 'Помощник TABLE', subtitle: 'Бронь · меню · депозит', close: 'Закрыть',
         reset: 'Начать заново', input: 'Ваше сообщение', placeholder: 'Например: столик завтра в 19:00 на двоих',
         rules: 'Справочный режим: ответы по правилам и данным сайта', ai: 'Ответ сгенерирован ИИ на основе данных сайта — важное уточняйте у администратора',
         connection: 'Нет соединения с сервером. Попробуйте ещё раз.', unavailable: 'Помощник временно недоступен.',
         greeting: 'Здравствуйте! Я помощник TABLE. Подберу и забронирую столик, проверю свободное время, подскажу по меню и депозиту.',
         chips: ['Столик на сегодня', 'Столик на завтра в 19:00', 'Что посоветуете?', 'Нужен ли депозит?']},
    kk: {toggle: 'Көмекші', title: 'TABLE көмекшісі', subtitle: 'Брондау · мәзір · депозит', close: 'Жабу',
         reset: 'Қайта бастау', input: 'Хабарламаңыз', placeholder: 'Мысалы: ертең 19:00-ге екі адамға үстел',
         rules: 'Анықтама режимі: жауаптар ереже мен сайт деректері бойынша', ai: 'Жауапты ЖИ сайт деректері негізінде жасады — маңыздысын әкімшіден нақтылаңыз',
         connection: 'Сервермен байланыс жоқ. Қайталап көріңіз.', unavailable: 'Көмекші уақытша қолжетімсіз.',
         greeting: 'Сәлеметсіз бе! Мен TABLE көмекшісімін. Үстел таңдап брондаймын, бос уақытты тексеремін, мәзір мен депозит туралы айтамын.',
         chips: ['Бүгінге үстел', 'Ертең 19:00-ге үстел', 'Не ұсынасыз?', 'Депозит керек пе?']},
    en: {toggle: 'Assistant', title: 'TABLE Assistant', subtitle: 'Booking · menu · deposit', close: 'Close',
         reset: 'Start over', input: 'Your message', placeholder: 'e.g. a table tomorrow at 7 pm for two',
         rules: 'Help mode: answers come from rules and site data', ai: 'AI-generated from site data — please confirm important details with staff',
         connection: 'Could not reach the server. Please try again.', unavailable: 'The assistant is temporarily unavailable.',
         greeting: "Hi! I'm the TABLE assistant. I can find and book a table, check free times, and help with the menu and deposit.",
         chips: ['A table for today', 'Tomorrow at 7 pm', 'What do you recommend?', 'Do I need a deposit?']}
  };
  const lang = () => {
    let value = null;
    try { value = localStorage.getItem('table-language'); } catch { value = null; }
    return Object.hasOwn(copy, value) ? value : 'ru';
  };
  const tr = key => copy[lang()][key];

  const root = document.createElement('div');
  root.dataset.i18nIgnore = '';
  root.className = 'tbl-assistant';
  root.innerHTML = `
    <button id="table-help-toggle" type="button" aria-controls="table-help-panel" aria-expanded="false">
      <span class="tbl-dot" aria-hidden="true"></span><span class="tbl-toggle-label"></span>
    </button>
    <section id="table-help-panel" role="dialog" aria-modal="false">
      <header>
        <div><strong class="tbl-title"></strong><small class="tbl-subtitle"></small></div>
        <div class="tbl-head-actions">
          <button id="table-help-reset" type="button" title="">↺</button>
          <button id="table-help-close" type="button">×</button>
        </div>
      </header>
      <div id="table-help-messages" role="log" aria-live="polite"></div>
      <div id="table-help-chips" class="tbl-chips"></div>
      <form id="table-help-form">
        <input id="table-help-input" maxlength="500" autocomplete="off" required>
        <button id="table-help-send" type="submit" aria-label="Send">➤</button>
      </form>
    </section>`;
  document.body.appendChild(root);
  const $ = sel => root.querySelector(sel);
  const toggle = $('#table-help-toggle'), panel = $('#table-help-panel'), form = $('#table-help-form');
  const input = $('#table-help-input'), send = $('#table-help-send'), messages = $('#table-help-messages');
  const chipsBox = $('#table-help-chips');

  const add = (value, who = 'bot', mode = '') => {
    const el = document.createElement('div');
    el.className = 'table-help-msg ' + (who === 'me' ? 'me' : 'bot');
    el.textContent = value;
    if (mode) {
      const badge = document.createElement('span');
      badge.className = 'tbl-mode tbl-mode-' + mode;
      badge.textContent = mode === 'ai' ? 'ИИ' : 'i';
      badge.title = mode === 'ai' ? tr('ai') : tr('rules');
      el.appendChild(badge);
    }
    messages.appendChild(el);
    messages.scrollTop = messages.scrollHeight;
    return el;
  };
  const addLink = action => {
    const a = document.createElement('a');
    a.href = action.url; a.textContent = action.label; a.className = 'assistant-payment-link';
    messages.appendChild(a);
    messages.scrollTop = messages.scrollHeight;
  };
  const setChips = list => {
    chipsBox.innerHTML = '';
    (list || []).forEach(label => {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'tbl-chip'; b.textContent = label;
      b.addEventListener('click', () => submit(label));
      chipsBox.appendChild(b);
    });
  };
  const typing = () => {
    const el = document.createElement('div');
    el.className = 'table-help-msg bot tbl-typing';
    el.innerHTML = '<i></i><i></i><i></i>';
    messages.appendChild(el);
    messages.scrollTop = messages.scrollHeight;
    return el;
  };
  const updateLanguage = () => {
    $('.tbl-toggle-label').textContent = tr('toggle');
    $('.tbl-title').textContent = tr('title');
    $('.tbl-subtitle').textContent = tr('subtitle');
    panel.setAttribute('aria-label', tr('title'));
    $('#table-help-close').setAttribute('aria-label', tr('close'));
    $('#table-help-reset').setAttribute('aria-label', tr('reset'));
    $('#table-help-reset').title = tr('reset');
    input.setAttribute('aria-label', tr('input'));
    input.placeholder = tr('placeholder');
  };
  const greet = () => { messages.innerHTML = ''; add(tr('greeting')); setChips(tr('chips')); };
  const setOpen = value => {
    panel.classList.toggle('open', value);
    toggle.setAttribute('aria-expanded', String(value));
    if (value) input.focus(); else toggle.focus();
  };
  async function api(body) {
    const response = await fetch('/api/assistant/chat', {
      method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': token},
      body: JSON.stringify(body)
    });
    let data = {};
    try { data = await response.json(); } catch { data = {}; }
    return {ok: response.ok, data};
  }
  async function submit(text) {
    const question = (text ?? input.value).trim();
    if (!question) return;
    add(question, 'me');
    input.value = '';
    send.disabled = true;
    setChips([]);
    const dots = typing();
    try {
      const {ok, data} = await api({message: question, language: lang()});
      dots.remove();
      if (!ok || !data.success) { add(data.message || tr('unavailable')); return; }
      add(data.answer, 'bot', data.mode === 'ai' ? 'ai' : 'rules');
      if (data.action && data.action.type === 'link') addLink(data.action);
      setChips(data.chips);
    } catch {
      dots.remove();
      add(tr('connection'));
    } finally {
      send.disabled = false;
      input.focus();
    }
  }
  toggle.addEventListener('click', () => setOpen(!panel.classList.contains('open')));
  $('#table-help-close').addEventListener('click', () => setOpen(false));
  $('#table-help-reset').addEventListener('click', async () => { await api({reset: true}).catch(() => null); greet(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && panel.classList.contains('open')) setOpen(false); });
  form.addEventListener('submit', e => { e.preventDefault(); submit(); });
  window.addEventListener('table-language-change', () => { updateLanguage(); greet(); });
  updateLanguage();
  greet();
})();
