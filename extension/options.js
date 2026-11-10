const token = document.querySelector('#token'), port = document.querySelector('#port');
chrome.storage.local.get(['token', 'port']).then(data => {token.value = data.token || ''; port.value = data.port || 8765;});
document.querySelector('form').addEventListener('submit', async event => {
  event.preventDefault();
  await chrome.storage.local.set({token: token.value.trim(), port: Number(port.value)});
  document.querySelector('#status').textContent = 'Сохранено. Значок ON означает подключение к серверу.';
});
const captureStatus = document.querySelector('#capture-status');
for (const action of ['start','stop']) document.querySelector('#capture-'+action).addEventListener('click', async () => {
  try {
    const response = await chrome.runtime.sendMessage({type:'capture-'+action});
    captureStatus.textContent = response?.ok ? action === 'start' ? 'Музыкальная вкладка подключена. Звук продолжает играть.' : 'Захват остановлен.' : response?.error || 'Не удалось включить захват.';
  } catch {captureStatus.textContent='Обновите расширение и попробуйте снова.';}
});
chrome.storage.session.get('captureStatus').then(data => {captureStatus.textContent=data.captureStatus || 'Вкладка ещё не выбрана.';});
