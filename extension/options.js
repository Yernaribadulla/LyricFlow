import {translate, translateTree} from './localize.js';
let language='ru', dictionary={};
const tr=text=>translate(text,language,dictionary);
function renderLanguage(value) {
  language=value==='en'?'en':'ru';document.documentElement.lang=language;
  translateTree(document.body,language,dictionary);
}
Promise.all([fetch(chrome.runtime.getURL('translations.json')).then(r=>r.json()),chrome.storage.session.get('language')])
  .then(([strings,data])=>{dictionary=strings;renderLanguage(data.language || language);}).catch(()=>{});
const token = document.querySelector('#token'), port = document.querySelector('#port');
const status = document.querySelector('#status');
function showConnection(value) {
  const messages={connected:'Подключено к LyricFlow.',connecting:'Проверяем подключение…',missing_token:'Вставьте токен из раздела «Система» приложения LyricFlow.',unauthorized:'Неверный токен. Скопируйте токен подключения из раздела «Система» LyricFlow — не токен из ссылки оверлея.',disconnected:'Нет соединения с LyricFlow. Проверьте, запущено ли приложение и указан ли порт 8765.',outdated:'Фоновая часть расширения не обновилась или не запущена. Откройте chrome://extensions и нажмите ↻ на карточке LyricFlow, затем обновите вкладку с музыкой.'};
  status.textContent=tr(messages[value] || messages.disconnected);
  document.querySelector('#capture-start').disabled=value!=='connected';
}
showConnection('connecting');
chrome.runtime.sendMessage({type:'bridge-status'}).then(data=>showConnection(data?.status || 'outdated')).catch(()=>showConnection('outdated'));
chrome.storage.onChanged.addListener((changes,area)=>{
  if(area==='session' && changes.connectionStatus)showConnection(changes.connectionStatus.newValue);
  if(area==='session' && changes.language)renderLanguage(changes.language.newValue);
  if(area==='session' && changes.captureStatus)captureStatus.textContent=tr(changes.captureStatus.newValue || 'Вкладка ещё не выбрана.');
});
chrome.storage.local.get(['token', 'port']).then(data => {token.value = data.token || ''; port.value = data.port || 8765;});
document.querySelector('form').addEventListener('submit', async event => {
  event.preventDefault();
  showConnection('connecting');
  try {
    await chrome.storage.local.set({token: token.value.trim(), port: Number(port.value)});
    await chrome.runtime.sendMessage({type:'bridge-connect'});
    const result=await chrome.runtime.sendMessage({type:'bridge-status'});showConnection(result?.status || 'outdated');
  } catch {showConnection('outdated');}
});
const captureStatus = document.querySelector('#capture-status');
for (const action of ['start','stop']) document.querySelector('#capture-'+action).addEventListener('click', async () => {
  try {
    const response = await chrome.runtime.sendMessage({type:'capture-'+action});
    captureStatus.textContent = tr(response?.ok ? action === 'start' ? 'Музыкальная вкладка подключена. Звук продолжает играть.' : 'Захват остановлен.' : response?.error || 'Не удалось включить захват.');
  } catch {captureStatus.textContent=tr('Обновите расширение и попробуйте снова.');}
});
chrome.storage.session.get('captureStatus').then(data => {captureStatus.textContent=tr(data.captureStatus || 'Вкладка ещё не выбрана.');});
