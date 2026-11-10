import type {State} from './types';

export interface LyricsPresentation {
  hidden: boolean;
  title: string;
  description: string;
  status: string;
  action: 'text'|'search'|'source'|null;
}

/** Detection and availability of timed lyrics are separate states. */
export function lyricsPresentation(state: Pick<State, 'source_id'|'track'|'lyrics'|'status'> & {settings?: Pick<State['settings'], 'selected_source'|'auto_detection'>}): LyricsPresentation {
  const view = (title: string, description: string, status: string, action: LyricsPresentation['action'] = null, hidden = false) =>
    ({title, description, status, action, hidden});
  if (!state.source_id && state.settings?.selected_source) return view('Выбранная вкладка недоступна', 'Сохранённая вкладка закрыта или браузер был перезапущен. Включите автовыбор, чтобы подключить текущую музыку.', 'Ожидание выбранной вкладки', 'source');
  if (!state.source_id && state.settings?.auto_detection === false) return view('Определение музыки выключено', 'Включите автовыбор источника, чтобы подключить текущую музыку.', 'Автоопределение выключено', 'source');
  if (!state.source_id) return view('Включите свою музыку', 'Запустите песню. Если она уже играет, обновите музыкальную вкладку и проверьте подключение расширения.', 'Нет активного источника');
  if (!state.track?.title) return view('Не удалось определить песню', 'Источник подключён, но название недоступно. Укажите песню в ручном поиске или импортируйте LRC.', 'Название песни недоступно', 'search');
  if (state.status === 'Searching lyrics') return view('Ищем текст песни', 'Песня определена. Проверяем, есть ли текст с временными метками.', 'Поиск текста…');
  switch (state.lyrics.mode) {
    case 'synced': return view('', '', 'Синхронизированный текст', null, true);
    case 'plain': return view('Текст найден, но без таймкодов', 'Песня определена и подключение работает. Найденный текст не содержит времени строк, поэтому автоматический оверлей для этой версии недоступен. Откройте текст или импортируйте синхронизированный LRC.', 'Текст без таймкодов · автосинхронизация недоступна', 'text');
    case 'instrumental': return view('Инструментальная композиция', 'Источник текстов пометил эту запись как инструментальную. При необходимости выберите другой результат или импортируйте LRC.', 'Инструментальная композиция', 'search');
    default:
      if (state.status.includes('service unavailable')) return view('Сервис текстов недоступен', 'Песня определена, но получить текст сейчас не удалось. Попробуйте поиск позже или импортируйте LRC.', 'Ошибка загрузки текста', 'search');
      return view('Синхронизированный текст не найден', 'Песня определена, но подходящего текста пока нет. Уточните название в поиске или импортируйте LRC с временными метками.', 'Подходящий текст не найден', 'search');
  }
}
