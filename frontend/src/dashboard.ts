import {connect} from './socket';
import {lyricsPresentation} from './lyrics-status';
import type {Settings, State} from './types';
import {version as uiVersion} from '../package.json';
import {diagnostic, getLanguage, setLanguage, t, translateUI, type Language} from './i18n';

const icon = (name: string) => ({wave: '≋', appearance: '◈', playback: '▷', system: '⚙', overlay: '▣'}[name] || '•');
export function mountDashboard(root: HTMLElement, token: string) {
  document.body.className = 'dashboard-page';
  const languagePicker = () => '<div class="language-picker" role="group" aria-label="Language / Язык"><button type="button" data-language="en">ENG</button><button type="button" data-language="ru">РУС</button></div>';
  if (!token) {
    root.innerHTML = `<main class="login"><div class="brand-mark">≋</div><h1>LyricFlow</h1><p>Музыка становится видимой.</p><form id="login"><label>Локальный токен<input id="token" type="password" autocomplete="off" required></label><button class="primary">Открыть панель</button></form><small>Запустите Start-LyricFlow.cmd — панель подключится автоматически.<br>Либо скопируйте токен из %LOCALAPPDATA%\\LyricFlow\\token.txt.</small></main>`;
    root.querySelector('main')!.insertAdjacentHTML('afterbegin',languagePicker());
    root.querySelectorAll<HTMLButtonElement>('[data-language]').forEach(button=>button.onclick=()=>{setLanguage(button.dataset.language as Language);translateUI(root);});
    translateUI(root);
    root.querySelector('form')!.onsubmit = event => {event.preventDefault(); sessionStorage.setItem('lyricflow-token', (root.querySelector('#token') as HTMLInputElement).value.trim()); location.reload();};
    return;
  }
  root.innerHTML = `<aside class="sidebar"><a class="brand" href="/"><span class="brand-mark">≋</span>LyricFlow<span class="beta">BETA</span></a>
    <div class="nav-label">WORKSPACE</div><nav><button class="nav active" data-tab="studio">${icon('wave')}<span>Студия</span></button><button class="nav" data-tab="appearance">${icon('appearance')}<span>Оформление</span></button><button class="nav" data-tab="playback">${icon('playback')}<span>Воспроизведение</span></button><button class="nav" data-tab="overlay">${icon('overlay')}<span>Оверлей</span></button><button class="nav" data-tab="system">${icon('system')}<span>Система</span></button></nav>
    <div class="sidebar-bottom"><span class="status-dot" id="connection-dot"></span><span id="connection">Подключение…</span><small>LOCAL ENGINE · подключение…</small></div></aside>
    <main class="workspace"><header><div><div class="eyebrow">YOUR MUSIC, IN MOTION</div><h1 id="page-title">Студия</h1></div><a id="open-overlay" class="button" target="_blank">Открыть оверлей ↗</a></header>
    <section data-panel="studio"><div class="studio-grid"><div class="preview-card"><div class="card-heading"><span><span class="status-dot"></span>LIVE PREVIEW</span><span class="muted" id="canvas-size">1920 × 1080</span></div><div class="preview-screen"><div class="preview-empty" id="preview-empty"><div class="empty-wave">▂ ▅ █ ▃ ▆ ▂</div><h2>Включите свою музыку</h2><p>Подключите расширение и запустите песню.<br>Синхронизированный текст появится здесь.</p></div><div class="preview-viewport"><iframe title="Предпросмотр прозрачного оверлея" id="preview"></iframe></div><div class="preview-watermark">TRANSPARENT CANVAS</div></div><div class="preview-footer"><span>◉ Прозрачный фон</span><span>Анимация следует за музыкой</span></div></div>
    <div class="now-card"><div class="eyebrow">СЕЙЧАС ИГРАЕТ</div><div class="album-art">≋</div><h2 id="track-title">Ожидание музыки</h2><p id="track-artist">YouTube · YouTube Music · HTML5</p><div class="progress"><div id="progress-fill"></div></div><div class="time-row"><span id="position">0:00</span><span id="duration">0:00</span></div><div class="track-status" id="playback-status">Нет активного источника</div><div class="provider-status" id="lyrics-status">Подключите браузер</div></div></div>
    <div class="lower-grid"><section class="card"><div class="card-heading"><h2>Стиль оверлея</h2><span class="muted">Выберите настроение</span></div><div class="presets">${['cinematic','minimal','karaoke','compact'].map((mode, i) => `<button class="preset" data-mode="${mode}"><span class="preset-art art-${mode}"><i></i><b>${['Make it move','Less is more','Sing along','Stay in frame'][i]}</b><i></i></span><strong>${mode[0].toUpperCase() + mode.slice(1)}</strong><small>${['Три строки, плавный переход','Только главное','Подсветка по таймкодам','Субтитры для стрима'][i]}</small></button>`).join('')}</div></section>
    <section class="card"><div class="card-heading"><h2>Синхронизация</h2><span class="pill">LIVE</span></div><p class="muted">Если слова опаздывают, увеличьте offset.</p><div class="offset-control"><button id="offset-minus" aria-label="Уменьшить сдвиг">−</button><strong id="offset-value">0 <small>ms</small></strong><button id="offset-plus" aria-label="Увеличить сдвиг">+</button></div><p class="hint">Шаг 100 мс · сохраняется автоматически</p><label>Источник<select id="source"><option value="">Автоматический выбор</option></select></label></section></div>
    <section class="card connect-card"><div><span class="eyebrow">READY TO GO LIVE?</span><h2>Добавьте музыку в свой эфир</h2><p class="muted">Скопируйте URL в Browser Source вашей программы трансляции.</p></div><button class="primary" id="copy-url">Копировать URL ↗</button></section>
    </section>
    <form id="settings"><section data-panel="appearance" hidden><div class="section-intro"><h2>Ваш визуальный почерк</h2><p>Настройте типографику и движение. Изменения появятся в оверлее после сохранения.</p></div><div class="settings-grid" id="appearance-fields"></div></section>
    <section data-panel="playback" hidden><div class="settings-grid" id="playback-fields"></div><div class="card manual"><h2>Поиск текста</h2><p class="muted">При неточных метаданных выберите композицию самостоятельно.</p><div class="search-row"><input id="search-title" placeholder="Название песни" aria-label="Название песни"><input id="search-artist" placeholder="Исполнитель" aria-label="Исполнитель"><button type="button" id="search-button">Найти</button></div><div id="search-results"></div><label class="file-label">Импорт .lrc или .txt<input type="file" id="import-file" accept=".lrc,.txt"></label><details><summary>Обычный текст без синхронизации</summary><pre id="plain-lyrics"></pre></details></div></section>
    <section data-panel="overlay" hidden><div class="card"><h2>Холст для трансляции</h2><p class="muted">Размеры браузерного источника в OBS должны совпадать с выбранным холстом.</p><div class="preset-sizes"><button type="button" data-size="1920,1080">Full HD · 1920 × 1080</button><button type="button" data-size="2560,1440">QHD · 2560 × 1440</button></div></div><div class="settings-grid" id="overlay-fields"></div><div class="card"><h2>Подключение к эфиру</h2><label>URL Browser Source<input readonly id="overlay-url"></label><p class="muted">OBS: Источники → Браузер → URL, размер холста, 60 FPS.<br>TikTok: используйте браузерный источник, если он доступен. Иначе запустите окно захвата через меню в трее. Для зелёного фона выберите Chroma window.</p></div></section>
    <section data-panel="system" hidden><div class="settings-grid" id="system-fields"></div><div class="card"><h2>Расширение браузера</h2><p>В Chrome / Edge откройте страницу расширений, включите режим разработчика и загрузите папку <code>extension</code>. Вставьте токен в настройки расширения и обновите музыкальные вкладки.</p><button type="button" id="copy-token">Копировать токен подключения</button><p id="windows-status" class="muted"></p><p class="hint">Автозапуск, трей и окно захвата обслуживает Windows launcher. LAN binding применяется после перезапуска; открывает доступ через локальную сеть.</p></div><div class="card actions"><button type="button" id="clear-cache">Очистить кеш</button><button type="button" id="show-logs">Показать журнал</button><button type="button" id="logout">Выйти из панели</button><pre id="logs"></pre></div></section>
    <footer id="save-bar" hidden><span>Настройки сохраняются на этом компьютере</span><button class="primary" type="submit">Сохранить изменения</button></footer></form>
    <div class="toast" id="toast" role="status" hidden></div><footer class="app-footer">LYRICFLOW <span>Made for your next live moment.</span></footer></main>`;
  let state: State|null = null, settings: Settings|null = null, overlayToken = '', lastSources = 0, searching = false, lastConnection = '', resettingAppearance = false;
  root.querySelector('header')!.insertAdjacentHTML('beforeend',languagePicker());
  root.querySelector('[data-panel="appearance"] .section-intro')!.insertAdjacentHTML('beforeend','<button type="button" id="reset-appearance">Сбросить оформление</button>');
  for(const id of ['track-title','track-artist','plain-lyrics','search-results','logs','source'])root.querySelector('#'+id)?.setAttribute('data-user-content','');
  const el = <T extends HTMLElement = HTMLElement>(id: string) => root.querySelector<T>(`#${id}`)!;
  const previewTitle = el('preview-empty').querySelector('h2')!;
  const previewDescription = el('preview-empty').querySelector('p')!;
  const previewActions = document.createElement('div'); previewActions.className = 'preview-actions';
  const sourceCheck = document.createElement('p'); sourceCheck.className='provider-status';sourceCheck.id='source-check';sourceCheck.setAttribute('data-user-content','');el('lyrics-status').after(sourceCheck);
  const personalButton = document.createElement('button'); personalButton.type='button'; personalButton.textContent='Оверлей для себя';personalButton.className='button';el('open-overlay').before(personalButton);
  personalButton.disabled = true;
  const serverWarning = document.createElement('p'); serverWarning.id='server-warning';serverWarning.className='card';serverWarning.hidden=true;root.querySelector('header')!.after(serverWarning);
  async function checkServer() {
    const health = await api('health');
    root.querySelector('.sidebar-bottom small')!.textContent = `LOCAL ENGINE · v${health.version || '?'}`;
    const mismatch = health.version !== uiVersion;
    serverWarning.hidden = !mismatch;
    serverWarning.textContent = t('Панель {ui} подключена к серверу {server}. Завершите LyricFlow через значок в трее и снова запустите Start-LyricFlow.cmd. Затем обновите эту страницу.').replace('{ui}',uiVersion).replace('{server}',health.version || t('неизвестной версии'));
    personalButton.disabled = mismatch;
    return health;
  }
  personalButton.onclick = async () => {try {
    const health = await checkServer();
    if (health.version !== uiVersion) return;
    if (!health.desktop_available) {toast('Для личного оверлея завершите сервер и запустите Start-LyricFlow.cmd без --headless.',true);return;}
    await api('desktop/personal',{});toast('Личное окно открыто. Кнопки под текстом появятся при наведении.');
  } catch(error) {toast((error as Error).message,true);}};
  previewActions.innerHTML = '<button type="button" class="primary" id="preview-action" hidden>Открыть текст</button><button type="button" id="preview-import" hidden>Импорт LRC</button>';
  el('preview-empty').append(previewActions);
  let toastTimer: ReturnType<typeof setTimeout>;
  function toast(message: string, error = false) {el('toast').textContent = t(message); el('toast').hidden = false; el('toast').classList.toggle('error', error); clearTimeout(toastTimer); toastTimer = setTimeout(() => el('toast').hidden = true, 5000);}
  async function api(path: string, body?: unknown) {
    const response = await fetch('/api/' + path, {method: body === undefined ? 'GET' : 'POST', headers: {'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json'}, body: body === undefined ? undefined : JSON.stringify(body)});
    if (!response.ok) {
      if (response.status === 401) throw new Error('Токен не принят. Выйдите из панели и подключитесь заново.');
      if (response.status === 404 && path === 'desktop/personal') throw new Error('Запущен старый сервер. Завершите LyricFlow через трей и запустите Start-LyricFlow.cmd заново.');
      const body = await response.json().catch(() => null);
      throw new Error(typeof body?.detail === 'string' ? t(body.detail) : t('Не удалось выполнить действие (ошибка {status}).').replace('{status}',String(response.status)));
    }
    return response.json();
  }
  const guarded = (fn: () => Promise<unknown>) => () => fn().catch(error => toast(error.message, true));
  function field(group: string, key: keyof Settings, label: string, type = 'number', min?: number, max?: number, step = 1, options?: string[]) {
    const wrapper = document.createElement('label'); wrapper.className = 'setting-field';
    const title = document.createElement('span'); title.textContent = t(label); wrapper.append(title);
    const input = options ? document.createElement('select') : document.createElement('input');
    input.name = key;
    if (input instanceof HTMLInputElement) {input.type = type; if (min !== undefined) input.min = String(min); if (max !== undefined) input.max = String(max); input.step = String(step);}
    options?.forEach(value => {const option = document.createElement('option'); option.value = value; option.textContent = t(value); input.append(option);});
    wrapper.append(input); el(group + '-fields').append(wrapper);
  }
  field('appearance','font_family','Шрифт','text'); field('appearance','font_size','Размер шрифта, px','number',12,160);
  field('appearance','font_weight','Насыщенность','number',100,900,100); field('appearance','color','Цвет текста','color');
  field('appearance','inactive_color','Неактивный текст','color'); field('appearance','outline','Обводка, px','number',0,5,.5);
  field('appearance','shadow','Тень, px','number',0,60); field('appearance','glow','Свечение, px','number',0,60);
  field('appearance','line_spacing','Межстрочный интервал','number',1,3,.1); field('appearance','max_width','Максимальная ширина, px','number',200,3840);
  field('appearance','alignment','Выравнивание','text',undefined,undefined,1,['left','center','right']);
  field('appearance','backing_vocals','Второй голос в скобках: subtle / normal / hide','text',undefined,undefined,1,['subtle','normal','hide']);
  field('appearance','animation_ms','Длительность анимации, мс','number',0,2000,10); field('appearance','intensity','Интенсивность движения','number',0,2,.1);
  const audioNotice = document.createElement('section'); audioNotice.className='card audio-notice';
  audioNotice.innerHTML='<h2>Эффекты под бит</h2><p>Пульсация, свечение, волны и частицы реагируют только на выбранную вкладку с музыкой. Звуки игры, Discord и других вкладок не влияют на эффекты. Звук анализируется локально и не сохраняется.</p><div class="audio-meter"><i id="audio-meter-fill"></i></div><p id="audio-status" role="status">Эффекты выключены</p><small>Включите эффекты ниже и сохраните настройки. Затем на вкладке с музыкой откройте расширение LyricFlow и нажмите «Эффекты из этой вкладки». При паузе или потере связи анимация останавливается.</small>';
  el('appearance-fields').before(audioNotice);
  field('appearance','fx_enabled','Включить эффекты под бит','checkbox');
  field('appearance','fx_pulse','Пульсация текста','checkbox'); field('appearance','fx_glow','Свечение под бит','checkbox');
  field('appearance','fx_waves','Световые волны','checkbox'); field('appearance','fx_particles','Частицы','checkbox');
  field('appearance','fx_intensity','Сила эффектов','number',0,1.5,.1); field('appearance','fx_sensitivity','Чувствительность к ударам','number',.5,3,.1);
  field('appearance','fx_color','Цвет эффектов','color');
  field('appearance','fx_halo','Световой ореол под бит','checkbox');field('appearance','fx_spark_rays','Лучи под бит','checkbox');
  field('playback','auto_karaoke','Автоматически включать karaoke при разметке слов','checkbox');
  field('playback','show_lyrics_status','Показывать в оверлее статус отсутствующего текста','checkbox');
  field('playback','show_intro',"Показывать music's coming... перед первой строкой",'checkbox');
  field('playback','show_music_gaps','Значок музыки в отмеченных проигрышах','checkbox');
  field('playback','compare_sources','Сверять данные браузера и Windows','checkbox');
  field('playback','compare_catalogs','Сравнивать тексты LRCLIB и lyrics.ovh','checkbox');
  field('playback','duration_filter','Фильтровать результаты по длительности','checkbox');
  field('playback','duration_tolerance_seconds','Допуск длительности, сек','number',1,30,.5);
  field('playback','offset_ms','Сдвиг текста, мс','number',-30000,30000,10); field('playback','latency_ms','Компенсация задержки, мс','number',-3000,3000,10);
  field('playback','auto_detection','Автовыбор источника','checkbox'); field('playback','auto_hide','Скрывать при отсутствии текста','checkbox'); field('playback','hide_on_pause','Скрывать на паузе','checkbox');
  field('overlay','width','Ширина холста','number',320,7680); field('overlay','height','Высота холста','number',180,4320);
  field('overlay','position_x','Положение X, %','number',0,100); field('overlay','position_y','Положение Y, %','number',0,100);
  field('system','start_with_windows','Запускать с Windows','checkbox'); field('system','minimize_to_tray','Сворачивать в трей','checkbox');
  field('system','launch_overlay','Открывать окно оверлея при запуске','checkbox'); field('system','lan_binding','Доступ из локальной сети (после перезапуска)','checkbox');
  function renderLanguage(language: Language) {
    setLanguage(language);translateUI(root);
    root.querySelectorAll<HTMLButtonElement>('[data-language]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.language===language)));
    const active=root.querySelector('.nav.active span');
    if(active)el('page-title').textContent=active.textContent;
    if(lastConnection==='connected')checkServer().catch(()=>{});
  }
  renderLanguage(getLanguage());
  root.querySelectorAll<HTMLButtonElement>('[data-language]').forEach(button=>button.onclick=guarded(async()=>{
    const language=button.dataset.language as Language;
    await api('settings/language',{language});renderLanguage(language);
  }));
  el('reset-appearance').onclick=guarded(async()=>{
    const button=el<HTMLButtonElement>('reset-appearance');button.disabled=true;resettingAppearance=true;
    try {
      const defaults=await api('settings/appearance/reset',{});settings=defaults;
      root.querySelectorAll<HTMLInputElement|HTMLSelectElement>('#appearance-fields [name]').forEach(input=>{
        const value=defaults[input.name];
        if(input instanceof HTMLInputElement && input.type==='checkbox')input.checked=value;
        else input.value=String(value);
      });
      toast('Оформление сброшено');
      root.querySelectorAll<HTMLElement>('[data-mode]').forEach(button=>button.classList.toggle('selected',button.dataset.mode===defaults.mode));
    } finally {button.disabled=false;resettingAppearance=false;}
  });
  function fillSettings(s: Settings) {
    settings = s;
    root.querySelectorAll<HTMLInputElement|HTMLSelectElement>('[name]').forEach(input => {
      const value = s[input.name as keyof Settings];
      if (input instanceof HTMLInputElement && input.type === 'checkbox') input.checked = Boolean(value); else input.value = String(value);
    });
    el('offset-value').textContent = `${s.offset_ms > 0 ? '+' : ''}${s.offset_ms} ms`;
    root.querySelectorAll<HTMLElement>('[data-mode]').forEach(button => button.classList.toggle('selected', button.dataset.mode === s.mode));
    el('canvas-size').textContent = `${s.width} × ${s.height}`;
    resizePreview();
  }
  function resizePreview() {
    if (!settings) return;
    const iframe = el<HTMLIFrameElement>('preview'), container = iframe.parentElement!;
    iframe.style.width = `${settings.width}px`; iframe.style.height = `${settings.height}px`;
    iframe.style.transform = `scale(${container.clientWidth / settings.width})`;
    container.style.height = `${container.clientWidth * settings.height / settings.width}px`;
  }
  new ResizeObserver(resizePreview).observe(el('preview').parentElement!);
  async function save(s: Settings) {fillSettings(await api('settings', s)); toast('Настройки сохранены');}
  const overlayUrl = () => `${location.origin}/overlay.html#token=${overlayToken}`;
  const copy = async (value: string) => {await navigator.clipboard.writeText(value); toast('Скопировано');};
  el('copy-url').onclick = guarded(() => copy(overlayUrl()));
  el('copy-token').onclick = guarded(() => copy(token));
  el('logout').onclick = () => {sessionStorage.removeItem('lyricflow-token'); location.reload();};
  root.querySelectorAll<HTMLElement>('[data-tab]').forEach(button => button.onclick = () => {
    root.querySelectorAll<HTMLElement>('[data-panel]').forEach(panel => panel.hidden = panel.dataset.panel !== button.dataset.tab);
    root.querySelectorAll('[data-tab]').forEach(tab => tab.classList.toggle('active', tab === button));
    el('page-title').textContent = button.textContent!.slice(1).trim(); el('save-bar').hidden = button.dataset.tab === 'studio'; resizePreview();
  });
  el('preview-action').onclick = guarded(async () => {
    if (state && lyricsPresentation(state).action === 'source') {
      const current = await api('settings');
      await api('settings', {...current, selected_source:null, auto_detection:true});
      return;
    }
    root.querySelector<HTMLButtonElement>('[data-tab="playback"]')!.click();
    el<HTMLInputElement>('search-title').value = state?.track?.title || '';
    el<HTMLInputElement>('search-artist').value = state?.track?.artist || '';
    if (state?.lyrics.mode === 'plain') {
      const details = el('plain-lyrics').closest('details')!;
      details.open = true; details.scrollIntoView({block: 'center'});
    } else el('search-title').focus();
  });
  el('preview-import').onclick = () => el<HTMLInputElement>('import-file').click();
  root.querySelectorAll<HTMLElement>('[data-mode]').forEach(button => button.onclick = guarded(async () => {if (settings) await save({...settings, mode: button.dataset.mode as Settings['mode']});}));
  root.querySelectorAll<HTMLElement>('[data-size]').forEach(button => button.onclick = () => {
    const [width, height] = button.dataset.size!.split(',').map(Number); if (settings) fillSettings({...settings, width, height});
  });
  el<HTMLFormElement>('settings').onsubmit = event => {
    event.preventDefault(); if (!settings) return;
    const next = {...settings} as unknown as Record<string, unknown>;
    root.querySelectorAll<HTMLInputElement|HTMLSelectElement>('[name]').forEach(input => {next[input.name] = input instanceof HTMLInputElement ? input.type === 'checkbox' ? input.checked : input.type === 'number' ? Number(input.value) : input.value : input.value;});
    save(next as unknown as Settings).catch(error => toast(error.message, true));
  };
  for (const [id, delta] of [['offset-minus', -100], ['offset-plus', 100]] as const) el(id).onclick = guarded(async () => {
    if (settings) fillSettings(await api('playback/offset', {offset_ms: Math.max(-30000, Math.min(30000, settings.offset_ms + delta))}));
  });
  el<HTMLSelectElement>('source').onchange = guarded(async () => {await api('source/select', {source_id: el<HTMLSelectElement>('source').value || null});});
  async function sources() {
    const list = await api('sources'); const select = el<HTMLSelectElement>('source');
    const chosen = state?.settings.selected_source || '';
    select.replaceChildren(new Option(t('Авто · активная вкладка браузера'), ''));
    for (const source of list) select.append(new Option(`${source.playing ? '▶' : 'Ⅱ'} ${source.name} · ${source.track.title || 'Unknown Track'}`, source.id));
    if (chosen && !list.some((source: {id: string}) => source.id === chosen)) select.append(new Option(t('Выбранная вкладка отключена'), chosen));
    select.value = chosen;
  }
  el('search-button').onclick = guarded(async () => {
    if (searching) return; searching = true;
    const button = el<HTMLButtonElement>('search-button'); button.disabled = true; button.textContent = t('Поиск…');
    const current = state?.track; const identity = state?.track_identity || '';
    try {
      const results = await api('lyrics/search', {title: el<HTMLInputElement>('search-title').value, artist: el<HTMLInputElement>('search-artist').value, duration: current?.duration || 0});
      el('search-results').replaceChildren();
      if (!results.length) el('search-results').textContent = t('Результатов нет. Уточните название или импортируйте LRC.');
      for (const result of results) {
        const row = document.createElement('button'); row.type = 'button'; row.className = 'search-result';
        const delta = current?.duration && result.duration ? ` · Δ ${Math.abs(current.duration-result.duration).toFixed(1)} ${t('сек')}` : '';
        row.textContent = `${result.artist} — ${result.title} · ${result.provider || 'LRCLIB'} · ${result.duration ? Math.round(result.duration)+' '+t('сек') : t('длительность неизвестна')}${delta} · ${result.synced ? 'LRC' : t('Обычный текст')}`;
        row.onclick = guarded(async () => {await api('lyrics/apply', {record_id: result.id, track_identity: identity}); toast('Текст выбран');});
        el('search-results').append(row);
      }
    } finally {searching = false; button.disabled = false; button.textContent = t('Найти');}
  });
  el<HTMLInputElement>('import-file').onchange = guarded(async () => {
    const file = el<HTMLInputElement>('import-file').files?.[0]; if (!file) return;
    if (file.size > 500000) throw new Error('Файл слишком большой (максимум 500 КБ)');
    await api('lyrics/import', {text: await file.text()}); toast('Текст импортирован');
  });
  el('clear-cache').onclick = guarded(async () => {await api('cache/clear', {}); toast('Кеш очищен');});
  el('show-logs').onclick = guarded(async () => {el('logs').textContent = (await api('logs')).text;});
  const time = (value: number) => `${Math.floor(value / 60)}:${String(Math.floor(value % 60)).padStart(2, '0')}`;
  connect('control', token, event => {
    state = event.state;
    const sameValues=settings && JSON.stringify({...settings,language:null})===JSON.stringify({...state.settings,language:null});
    if (!settings || event.type === 'state' || (event.type === 'settings_changed' && !sameValues && !resettingAppearance)) fillSettings(state.settings);
    if(settings)settings={...settings,language:state.settings.language};
    if(getLanguage()!==(state.settings.language || 'ru'))renderLanguage(state.settings.language || 'ru');
    el('track-title').textContent = state.track?.title || t('Ожидание музыки');
    el('track-artist').textContent = state.track?.artist || t('Unknown Track');
    el('position').textContent = time(state.position); el('duration').textContent = time(state.track?.duration || 0);
    el('progress-fill').style.width = `${Math.min(100, state.position / (state.track?.duration || 1) * 100)}%`;
    el('playback-status').textContent = state.source_id ? state.playing ? '▶ '+t('Воспроизведение') : 'Ⅱ '+t('На паузе') : t('Нет активного источника');
    const presentation = lyricsPresentation(state);
    el('lyrics-status').textContent = t(presentation.status);
    el('source-check').textContent = [diagnostic(state.source_note || ''), diagnostic(state.lyrics.metadata?.catalog_check || ''), state.lyrics.metadata?.duration_delta ? `${t('Расхождение длительности:')} ${state.lyrics.metadata.duration_delta} ${t('сек')}` : ''].filter(Boolean).join(' · ');
    el('plain-lyrics').textContent = state.lyrics.plain || t('Обычный текст отсутствует.');
    el('preview-empty').hidden = presentation.hidden;
    previewTitle.textContent = t(presentation.title);
    previewDescription.textContent = t(presentation.description);
    el('preview-action').hidden = !presentation.action;
    el('preview-action').textContent = presentation.action === 'source' ? 'Включить автовыбор' : presentation.action === 'text' ? 'Открыть текст' : 'Найти текст';
    el('preview-import').hidden = !presentation.action || presentation.action === 'source';
    for(const id of ['playback-status','preview-action','search-button'])translateUI(el(id));
    if (performance.now() - lastSources > 2500 || ['source_changed','track_changed','state'].includes(event.type)) {lastSources = performance.now(); sources().catch(() => {});}
  }, status => {
    if (status === 'connected' && lastConnection !== 'connected') checkServer().catch(error => toast(error.message,true));
    if (status !== 'connected') personalButton.disabled = true;
    lastConnection = status;
    el('connection').textContent = {connected: 'Движок подключён', disconnected: 'Переподключение…', unauthorized: 'Неверный токен'}[status] || status;
    el('connection-dot').classList.toggle('offline', status !== 'connected');
    translateUI(el('connection'));
  });
  api('status').then(data => {
    overlayToken = data.overlay_token;
    el<HTMLAnchorElement>('open-overlay').href = overlayUrl(); el<HTMLInputElement>('overlay-url').value = overlayUrl();
    el<HTMLIFrameElement>('preview').src = overlayUrl(); el('windows-status').textContent = `Windows Media Session: ${data.windows_media}`;
    connect('audio', overlayToken, () => {}, status => {
      if(status !== 'connected') {el('audio-status').textContent=t('Аудиоканал недоступен — запустите версию с эффектами');el('audio-meter-fill').style.width='0%';}
    }, frame => {
      const messages = {disabled:'Эффекты выключены',waiting:'Ожидание воспроизведения',waiting_tab:'На вкладке с музыкой нажмите «Эффекты из этой вкладки» в расширении',starting:'Подключение к музыкальной вкладке…',capturing:'Звук музыкальной вкладки подключён',unavailable:'Звук вкладки недоступен',error:'Ошибка анализа звука — подключите вкладку заново',stalled:'Нет свежих данных звука — проверьте музыкальную вкладку'};
      el('audio-status').textContent=t(messages[frame.status])+(frame.device ? ` · ${frame.device}` : '');
      el('audio-meter-fill').style.width=`${frame.available ? Math.round(frame.level*100) : 0}%`;
    });
  }).catch(error => toast(error.message, true));
}
