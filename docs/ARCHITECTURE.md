# Архитектура и протокол

```
HTMLMediaElement + MediaSession (page MAIN world)
  -> postMessage -> isolated content script
  -> MV3 service worker -> authenticated /ws/browser
  -> Source arbiter + monotonic playback clock
  -> LRCLIB -> SQLite cache -> LRC parser
  -> /ws/overlay -> performance.now -> binary search -> DOM/WAAPI
                  /ws/control -> desktop dashboard
Windows WinRT --------^ (fallback; browser has priority)
```

FastAPI работает в одном asyncio event loop. Все операции с Engine выполняются в этом loop; Qt работает в главном потоке и читает настройки через отдельное SQLite-соединение. WAL разрешает чтение настроек обоими потоками. Qt DLL загружаются до старта фонового WinRT, чтобы избежать гонки Windows loader.

Каждый источник имеет идентификатор установки расширения, браузерной сессии, вкладки и frame. После 12 секунд без checkpoint источник удаляется. Выбранный пользователем источник не заменяется автоматически. Авто-режим предпочитает браузер; продолжает текущую играющую вкладку; затем первую доступную играющую вкладку; затем текущую/первую приостановленную. Windows используется при отсутствии браузерных источников. Одновременно поддерживается до 64 источников.

Поиск асинхронный, отменяется при смене трека. Generation guard предотвращает подмену новым треком запоздалым ответом предыдущего поиска. Ручной импорт/выбор тоже инвалидирует незавершённый поиск. Метаданные нормализуются Unicode NFKC; шумовые суффиксы удаляются; версии live/remix/acoustic/sped up/slowed/cover сохраняются и должны совпадать. Проверяются длительность и исполнитель. Рейтинг 60% название + 30% исполнитель + 10% длительность. Автопринятие от 0.84; близкие кандидаты разных идентичностей отклоняются. При недостаточных метаданных используется ручной выбор.

Запросы LRCLIB последовательны, не чаще двух в секунду. Три попытки при транспортных/HTTP-сбоях; exponential backoff; Retry-After учитывается полностью с jitter. Успешные результаты кешируются на 7 дней, пустые — на 5 минут. Сетевые ошибки не кешируются как «текст отсутствует». Максимум 500 записей поиска и 64 МиБ JSON, до 100 кандидатов в записи и не более 2 МиБ на запись. Текст из кеша никогда не исполняется как HTML. Если поиск совместных исполнителей пуст, выполняется второй запрос по первому исполнителю; оценка совпадения учитывает полные исходные кредиты. Пунктуационные варианты одной записи не считаются неоднозначностью; среди близких дублей предпочтение синхронизированному тексту.

Сервер экстраполирует position по monotonic clock, учитывает playbackRate и транспортную задержку (до 300 мс по epoch timestamp с того же компьютера). Клиент получает позицию, измеряет половину RTT heartbeat и экстраполирует по `performance.now`. Коррекция до 150 мс распределяется на 250 мс; seek, смена трека, pause/resume, смена rate и reconnect применяются сразу. Положительный пользовательский offset и latency_ms прибавляются к времени поиска строки. Положительный LRC offset вычитается из таймкодов. Позиция ограничена длительностью.

RAF не обращается к серверу. Анимации создаются только при смене строки/стиля; opacity/transform; reduced motion отключает движение. Enhanced LRC выделяет слова по собственным временным меткам, обычный LRC — только строку. Plain lyrics показываются в отдельном блоке панели без фиктивной синхронизации. Пустая LRC-строка очищает экран при auto-hide.

## Эффекты под бит (0.2.0)

Захват включается пользователем на музыкальной вкладке через action popup или команду расширения. Service worker получает `tabCapture` stream ID; offscreen document с причиной `USER_MEDIA` открывает поток и анализирует его через Web Audio. Поток подключается к аудиовыходу, чтобы вкладка продолжала звучать. Анализатор отправляет только RMS-уровень и энергию баса (примерно 40–220 Гц) каждые 50 мс. Аудиофайлы и PCM не передаются серверу и не сохраняются.

Сообщения `audio_sample` идут через авторизованный `/ws/browser`: `source_id`, `available`, `level`, `bass`. Источник обязан уже существовать среди медиасессий. `AudioService` хранит независимый детектор для каждого источника, но публикует данные только активного выбранного источника. Тишина, пауза, выключенные эффекты и устаревшие данные не заменяются общим системным захватом.

Детектор сравнивает текущую энергию с недавним средним и предыдущим значением; минимальный интервал между ударами — 240 мс. Это эвристика onset detection, не BPM-анализ. Сообщения `AudioFrame` (`available`, `status`, `device`, `level`, `bass`, `beat`) публикуются через отдельный `/ws/audio`, который использует read-only overlay-токен. Поле `audio` доступно также в `/api/status`.

Оверлей рисует декорации на прозрачном canvas и меняет масштаб/свечение родительского блока строк. Переходы отдельных строк остаются независимыми. Количество частиц и колец ограничено; отключение, pause, stale data, auto-hide и reduced motion прекращают эффекты. Системный аудиовыход и микрофон не захватываются. Поток охватывает весь звук выбранной вкладки; разделения музыки, рекламы и речи внутри неё нет. Beat-эффекты для WinRT-сессий и вложенных iframe с другим source ID не подключаются автоматически.

## HTTP API

В 0.3.0 `LyricsCatalogs` объединяет основной LRCLIB и ограниченный по времени запрос lyrics.ovh. Тексты сравниваются отдельно от таймкодов; исходный LRC сохраняется. Второй API кешируется, его ошибка не уничтожает удачный основной ответ. Резервный результат — только plain. Ручной поиск объединяет кандидатов, у lyrics.ovh отрицательный стабильный ID и неизвестная длительность. Включённый фильтр исключает неизвестную/неподходящую длительность. Отключённый фильтр расширяет ручной поиск; автоматический выбор всё ещё использует консервативный score.

Сверка источников сравнивает нормализованные метаданные, длительность (±2 с), play/pause и текущую позицию (±2 с). Она может дополнить отсутствующего исполнителя, но не усредняет часы и не переключает источник. `Snapshot.source_agreement` и `source_note` показывают результат; `Lyrics.metadata` содержит результат сверки каталогов и длительности.

Строка LRC может иметь `end`, только если конечная метка Enhanced LRC задана явно. Клиент вычисляет отдельную сцену: строка, вступление, проигрыш, статус или отсутствие источника. Auto-karaoke выбирается по наличию word timestamps без записи изменения в Settings. Скобки получают собственные spans, в том числе через границы timed words.

`POST /api/desktop/personal` требует управляющий токен и доступный Qt runtime. Команда проходит через ограниченную thread-safe очередь и выполняется на GUI-потоке. Личное окно использует read-only overlay URL; proximity-таймер скрывает только native controls и переключает `WindowTransparentForInput`. Обычный OBS Browser Source элементов личного окна не содержит.

`GET /api/health` открыт и сообщает только версию/готовность. Остальные REST endpoints требуют `Authorization: Bearer <control token>`. Схемы OpenAPI: `/docs`.

| Endpoint | Назначение |
|---|---|
| GET /api/status | Полный snapshot, статус WinRT, read-only overlay token |
| GET /api/track, /api/lyrics, /api/sources, /api/settings | Текущие данные |
| POST /api/settings | Полная модель Settings; валидация Pydantic |
| POST /api/lyrics/search | `{title, artist, duration}`; список кандидатов |
| POST /api/lyrics/apply | `{record_id, track_identity}`; только из последнего поиска, защита от смены трека |
| POST /api/lyrics/import | `{text}`; UTF-8 LRC или plain |
| POST /api/source/select | `{source_id}` либо null для авто |
| POST /api/playback/offset | `{offset_ms}` |
| POST /api/cache/clear | Очистка кеша |
| GET /api/logs | Последние 40 КБ ротируемого журнала |

## WebSocket

Пути `/ws/browser`, `/ws/control`, `/ws/overlay`. Первое сообщение в течение 5 секунд: `{"type":"auth","token":"..."}`. Browser/control требуют управляющий токен, overlay — отдельный токен только для чтения. Токены не помещаются в query string, серверный access log отключён. Токен URL панели/оверлея читается из fragment, сохраняется в sessionStorage и убирается из адресной строки. Fragment остаётся в исходном URL Browser Source для восстановления после выгрузки.

Browser event описан `BrowserEvent` в `models.py`: type, source_id, source_name, kind, track, position, playing, rate, sent_at, sequence. Типы: checkpoint/play/pause/seeked/ended/track_changed/ratechange/waiting/removed. `track` содержит title, artist, album, duration, media_id. Сайт не получает управляющий токен. Server принудительно помечает вход из расширения как browser.

События для клиента описаны `StateEvent`: type, revision, server_time, state. Типы: state, track_changed, playback_updated, lyrics_loaded, lyrics_unavailable, playback_paused, playback_resumed, playback_seeked, settings_changed, source_changed. У всех одинаковая типизированная Snapshot-модель: track, track_identity, source_id, position, playing, rate, lyrics, lyrics_revision, settings, status. Полный snapshot при каждом событии даёт безопасное восстановление после пропущенных сообщений; lyrics_revision предотвращает перестройку DOM при checkpoint. Ограниченная очередь из двух состояний заменяет устаревшие сообщения медленному клиенту.

Heartbeat: `{"type":"ping","sent":123}` -> `{"type":"pong","sent":123}`. Browser каждые 20 с; UI каждые 10 с. Сервер закрывает соединение при 35 с тишины. Reconnect с backoff 0.5–15 с, jitter. После подключения UI получает полный snapshot, расширение — ready и передаёт свежие состояния. Старые pending checkpoints не воспроизводятся.

Без wildcard CORS. Host allowlist localhost/127.0.0.1, кроме явно включённого LAN. Read-only overlay не принимает управляющие команды. CSP запрещает сторонние скрипты, данные текста выводятся через textContent. Чужой сайт может подделать метаданные собственного медиаплеера — это не достоверный источник информации и не канал выполнения кода.

## Справочные источники

- [LRCLIB API](https://lrclib.net/docs): API, идентификация клиента, Retry-After.
- [Chrome service worker lifecycle](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle): пробуждение и сохранение состояния MV3.
- [Windows GSMTC](https://learn.microsoft.com/en-us/uwp/api/windows.media.control.globalsystemmediatransportcontrolssessionmanager): системные медиасессии.
- [PyWinRT](https://pywinrt.readthedocs.io/en/latest/): Python binding.
- [Qt WebEngineView](https://doc.qt.io/qtforpython-6/PySide6/QtWebEngineWidgets/QWebEngineView.html): настольный webview.
