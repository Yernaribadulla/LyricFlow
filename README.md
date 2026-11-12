# LyricFlow

**English** | [Русский](README.ru.md)

**Animated lyrics and music-reactive effects for Windows.** Turn the song playing in your browser into a transparent lyrics overlay for your stream, or keep a personal overlay above your game. Text pulse, glow, waves and particles can react to your music tab while game audio stays out of the effects.

**App 0.3.1 · Browser extension 0.2.2 · Beta.** LyricFlow runs locally. Internet access is needed for your music service, dependency installation and lyrics lookup. No LyricFlow account, paid API or API key is required.

![LyricFlow studio with original test lyrics](docs/verification/dashboard.png)

*Studio screenshot from version 0.1.0. The current app also includes beat effects, a personal overlay, English/Russian controls and additional settings.*

## Start here

1. [Install and launch LyricFlow](#install-and-launch).
2. [Connect the browser extension](#connect-your-music).
3. [Enable music-reactive effects](#enable-beat-effects).
4. Choose a [personal overlay](#personal-overlay-while-gaming) or a [stream overlay for OBS/TikTok](#stream-overlay-for-obs-and-tiktok).

Also: [Appearance](#appearance-and-language) · [Lyrics and timing](#lyrics-and-timing) · [Updates](#updating) · [Troubleshooting](#troubleshooting) · [Development](#development-and-building) · [Russian guide](README.ru.md)

## Install and launch

### Requirements

| Component | Requirement |
|---|---|
| Windows | Windows 10/11 x64 is the target; tested on Windows 11 |
| Music browser | Chrome or Chromium-based Edge 120+; Firefox is not supported |
| Python | Python 3.13 x64, available through the `py` launcher for the setup script |
| Node.js | Node.js 24.x with npm, available in your terminal |
| Git | For cloning and updating this repository |

Python, Node.js and Git are needed for installation from source. A complete prebuilt application folder does not require Python or Node.js on the receiving computer.

### Install from source

Install the prerequisites above, open a new **PowerShell** window, then run:

```powershell
git clone https://github.com/Yernaribadulla/LyricFlow.git
Set-Location LyricFlow
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\setup.ps1
.\Start-LyricFlow.cmd
```

Setup creates the Python environment, installs the locked dependencies and builds the interface. Wait until it reports that setup is ready. If a prerequisite was installed while the terminal was open, reopen PowerShell so it can find it.

The studio should open automatically. Click **ENG** in its top-right corner to switch from Russian to English. Your choice is saved.

For later launches, double-click **Start-LyricFlow.cmd** in the project folder. Keep LyricFlow running while you use an overlay.

**Downloading this repository alone is not an installation.** Git does not include a ready-to-run EXE, Python environment, dependencies or the compiled interface. Run the setup script before launching from source.

### If you received a prebuilt folder

Run `LyricFlow.exe` inside that folder. Keep the entire folder, including `_internal`, together; the EXE by itself is not a standalone application. Load the `extension` folder supplied alongside it when connecting your browser.

These instructions do not depend on a published installer or GitHub Release. To create a build yourself, see [Building the Windows app](#building-the-windows-app).

### Reopen or quit the app

- **Reopen the studio:** use the LyricFlow tray icon near the Windows clock → **Open studio**, or open [the local dashboard](http://127.0.0.1:8765/) while the app is running.
- **If the dashboard asks for a token:** run `Start-LyricFlow.cmd` again. With the server already running, it opens an authenticated browser tab.
- **Quit completely:** tray icon → **Quit LyricFlow**. Closing a browser tab or minimizing the studio can leave the server running.

## Connect your music

1. Launch LyricFlow.
2. In Chrome, open `chrome://extensions`. In Edge, open `edge://extensions`.
3. Enable **Developer mode**, choose **Load unpacked**, and select this project's **`extension`** folder—the one containing `manifest.json`.
4. In the LyricFlow studio, open **System → Copy connection token**.
5. Open the LyricFlow extension from your browser toolbar. Paste that token, leave the port at **8765**, and click **Connect**.
6. Wait for **Connected to LyricFlow**. The badge shows **ON** when connected.
7. **Reload your music tab**, then play a song. Reloading is required if the tab was already open when the extension was installed or updated.

LyricFlow has adapters for YouTube, YouTube Music and HTML5 audio/video. The studio should show the track and playback position. If several tabs are playing, choose the one you want under **Source** in the studio.

**Use the connection token from System, not the token from an overlay URL.** The app has separate control and read-only overlay tokens. An overlay token cannot connect the extension.

## Enable beat effects

Connecting the extension enables song detection. Audio-driven effects need one additional step:

1. Open **Appearance** in LyricFlow.
2. Turn on **Enable beat effects**, choose your effects, and click **Save changes**.
3. Switch to the tab playing your music.
4. Open the LyricFlow extension **on that tab** and click **Effects from this tab**.
5. Check that the popup reports the music tab is connected and that the audio meter in Appearance responds.

The same music source must be selected in LyricFlow. If the extension asks you to reload the tab, press F5 on the music page, start playback and try again.

Available effects include text pulse, beat glow, light waves, particles, a halo and rays. They are disabled by default. Audio keeps playing while it is analyzed.

**Only the selected tab's audio drives the effects.** Games, Discord, other applications and other tabs are excluded. All sound *inside* the selected tab—including ads or speech—belongs to that stream. LyricFlow does not separate vocals, music and speech inside one tab.

Use **Stop capture** in the extension to stop audio analysis. Turning off visual effects in the studio does not itself stop tab capture. After restarting the browser or reloading the extension, start capture again. `Alt+Shift+L` is the extension's shortcut for starting music-tab capture.

Windows media sessions can provide fallback track information, but they do not supply the browser audio needed for beat effects.

## Personal overlay while gaming

Click **Personal overlay** in the studio, or choose it from the tray menu. This requires the desktop launcher; it is unavailable in server-only mode.

- The personal window stays above other windows. The lyrics and empty space let mouse clicks pass through to your game.
- Hover below the lyrics to reveal the controls. They intentionally appear at **20% opacity**.
- Drag **Move** to reposition the overlay, including close to the screen edges.
- **Drag Resize** to resize the window and scale the text. It is a drag handle, not a click-to-resize button.
- **Close** hides the personal overlay. The studio and server keep running.

A small status card remains visible when music is paused, absent or disconnected, so you can locate the window. That card is not part of the normal browser source used for streaming.

For games, use borderless windowed mode. Exclusive fullscreen and individual anti-cheat behavior have not been verified. The personal overlay does not require screen or microphone capture.

## Stream overlay for OBS and TikTok

Use the **browser-source URL** for a transparent stream overlay. The personal overlay's buttons are not included in this source.

### OBS

1. In the LyricFlow studio, click **Copy URL ↗**.
2. In OBS, add **Sources → Browser** and paste the complete URL.
3. Match the width and height to LyricFlow's **Overlay** canvas, for example **1920 × 1080**. Set 60 FPS if available.
4. Place this source above your game or camera source.
5. Keep LyricFlow and your music browser running.

The page background is transparent. No chroma key is needed for a browser source.

### TikTok LIVE Studio

1. Click **Copy URL ↗** in LyricFlow.
2. In TikTok LIVE Studio, add a **Link / browser source**, if your version provides one.
3. Paste the complete copied URL, including its `#token=...` fragment, and match the source dimensions to the LyricFlow canvas.
4. Position the source above your other scene sources.

The copied address uses **`/overlay.html`**. Keep that path: the shorter `/overlay` address on `127.0.0.1` was rejected by the URL-format check in TikTok LIVE Studio 1.39.6. The `.html` address passed that check. Actual transparency and rendering inside your OBS/TikTok version still need to be checked in your scene; project browser tests do not certify those applications' final output.

If a browser source is unavailable, the tray menu offers **Transparent capture window** and **Chroma capture window** for window capture. The chroma background is **`#00FF00`**. The chroma window can stay open behind your game; the personal overlay is the window intended to stay on top. Chroma key can damage translucent text, glow and particles, so a browser source is preferable when available.

After updating LyricFlow, **refresh the browser source in OBS/TikTok** so it loads the new renderer.

Additional integration notes, in Russian: [OBS](docs/OBS.md) · [TikTok LIVE Studio](docs/TIKTOK.md).

## Appearance and language

Use **ENG / РУС** in the studio header to change the interface language. This also changes overlay status messages and desktop menus. A connected extension receives the choice on its next connection check, within about 20 seconds. Song titles, artists, lyrics and your input are not translated.

| Mode | What it displays |
|---|---|
| Cinematic | Previous, current and next lines; the next line moves smoothly into the current position |
| Minimal | The current line only |
| Karaoke | Timed word highlighting when the lyrics contain word timestamps |
| Compact | Smaller subtitles for streaming |

Appearance controls include font, size, weight, colors, outline, shadow, glow, line spacing, width, alignment, animation and beat effects. Click **Save changes** to apply form edits. Style presets, source selection and the studio's offset buttons apply immediately.

Parenthesized backing vocals such as `(ooh)` appear below the lead lyric at 65% of its font size. You can make them subtle, normal or hidden. This uses parentheses already present in the lyrics; it does not identify singers from audio.

**Reset appearance** restores the default style, typography, animation and all effect settings immediately. Beat effects are **off** by default. It preserves language, connection tokens, source selection, synchronization, canvas size/position and system preferences. Unsaved fields in other sections are also kept in the form.

Animation duration controls how long a line transition takes. Cinematic preserves the moving lines instead of instantly replacing their text; the current line does not fade to zero on each change. If you still see the previous behavior after updating, restart the app and refresh your stream's browser source.

## Lyrics and timing

**Track detection and lyric availability are separate.** A recognized song does not guarantee that synchronized lyrics exist for that recording.

LyricFlow reads track metadata and playback position from the player, then looks for matching lyrics in **LRCLIB**. The optional **lyrics.ovh** comparison can provide plain-text fallback lyrics. It is not an independent verification of timestamps: catalogs may share sources.

| Status | Meaning and next step |
|---|---|
| Synchronized lyrics | Line timestamps are available; the overlay follows playback |
| Lyrics found without timing | Read them in the studio or import a timed LRC; plain text cannot scroll automatically |
| Lyrics not found | Refine the title/artist in Playback or import your own LRC |
| Lyrics service unavailable | Retry later or import a local file |
| Instrumental track | The provider marked this recording as instrumental; choose another result if incorrect |

For manual selection, open **Playback**, search by title and artist, and select the correct recording. You can also import a UTF-8 **`.lrc`** or **`.txt`** file up to 500 KB. A plain text file does not gain timestamps when imported.

Example with original test lyrics:

```lrc
[ar:LyricFlow]
[ti:Test Signal]
[00:00.00]A small light wakes
[00:02.00]Across the quiet room
[00:04.00]We keep the rhythm close
[00:06.00]And let the morning bloom
[00:09.00]
```

The final empty timestamp marks the end of the last lyric. Enhanced LRC word timestamps allow Karaoke to highlight individual words. LyricFlow does not invent word timing or transcribe audio.

**If lyrics are late, increase the offset.** Positive offset shows lyrics earlier; negative offset shows them later. The studio buttons adjust it in 100 ms steps. An offset fixes constant delay, not a different remix, live version, video edit or incorrect LRC.

The duration filter normally allows a five-second difference between the player and a catalog recording. Its tolerance and optional source/catalog comparisons are in Playback. Untimed fallback lyrics remain explicitly untimed.

Beat detection controls decoration, not lyric timing. It estimates sudden changes in volume and bass rather than producing an exact BPM grid.

## Updating

First choose **Quit LyricFlow** from the tray. Closing only the studio or a browser tab may leave the old server running.

From your project folder, with any local source changes already committed:

```powershell
git pull --ff-only
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\setup.ps1
.\Start-LyricFlow.cmd
```

Then:

1. Open `chrome://extensions` or `edge://extensions` and click **↻** on LyricFlow's card. The current extension version is **0.2.2**.
2. Reload your music tabs and the studio page.
3. On your music tab, click **Effects from this tab** again.
4. Refresh the overlay browser source in your streaming application.

For a prebuilt installation, replace the complete application folder, including `_internal`. Settings and cached lyrics are stored separately from the app. If you moved the unpacked extension folder, load its new location in the browser.

## Troubleshooting

| Problem | What to do |
|---|---|
| `py`, `node`, `npm` or `git` is not found | Install the requirements and reopen PowerShell. The setup script uses `py -3.13` and `npm.cmd` |
| Extension cannot connect | Start LyricFlow, check port 8765 and copy the connection token from System |
| Invalid token | Use **System → Copy connection token**, not the token from a stream URL |
| Extension is ON, but no track appears | Reload the music tab after installing/updating the extension, then play a song |
| Selected tab is unavailable | Click **Enable automatic selection** in the studio or choose the current music source |
| Track appears, but lyrics do not | Read the lyric status; try manual search or import a timed LRC |
| Music plays, but effects are absent | Enable and save beat effects, capture the music tab, check the selected source and audio meter; reduced-motion settings suppress animation |
| The tab is not sending metadata | Reload that tab with F5, play the song and reconnect effects |
| A different source is selected | Select the captured music tab in the studio, or enable automatic selection |
| Music stops after starting capture | Stop capture in the extension, reload the music tab and reconnect it |
| TikTok rejects the link | Copy a fresh URL from LyricFlow and keep `/overlay.html` plus the full token fragment |
| Empty stream overlay | Check that the server is running, the full URL is present, and timed lyrics are available; also check pause/hide settings |
| The personal Resize button does nothing | Drag it; a simple click does not resize the window |
| Old UI, old animations or a 404 after updating | Fully quit the old server, rerun setup, restart LyricFlow and refresh the studio/stream source |

Logs are available under **System → Show log** and in `%LOCALAPPDATA%\LyricFlow\lyricflow.log`. When reporting a problem, include the app/extension versions, browser and steps to reproduce. Remove tokens and private data from logs or screenshots before sharing them.

## Local data and privacy

Settings, lyric cache, tokens and logs live in **`%LOCALAPPDATA%\LyricFlow`**. To back them up, quit the app and copy this folder. You can clear the lyric cache from System.

- Track metadata and playback position are sent to the local server. Catalog searches send title/artist information to LRCLIB and, when enabled, lyrics.ovh.
- Tab audio is analyzed locally in memory. Only numeric volume/bass levels go to the backend; audio is not recorded or uploaded. The microphone and system-wide audio output are not captured.
- The server listens on `127.0.0.1` by default. Control requests and the overlay use separate tokens. Do not publish your connection token or your personal overlay URL.
- Local tokens, databases, dependencies, logs and build artifacts are excluded from Git.

Optional LAN access is intended for a trusted local network and takes effect after restarting. It does not add TLS. For OBS on another computer, use the LyricFlow computer's LAN address instead of `127.0.0.1` and configure the firewall as needed.

## Development and building

Run these commands from the repository root after setup:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit tests/integration -q
.\.venv\Scripts\python.exe -m ruff check backend desktop scripts tests
node --test tests/extension/background.test.cjs tests/extension/options.test.cjs tests/extension/media.test.cjs
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

Browser tests use an isolated Chromium profile, a fixture server on port **18865**, original test lyrics and fixture audio:

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
$env:LYRICFLOW_E2E = '1'
.\.venv\Scripts\python.exe -m pytest tests/e2e -q
```

Do not run these E2E tests in parallel: they share a port. Real tab-capture acceptance is a separate opt-in test requiring a manual browser gesture; see [the Russian development guide](README.ru.md#разработка-и-проверки). Renderer tests using injected audio levels do not prove that browser capture permission was granted.

### Server-only mode

```powershell
.\.venv\Scripts\python.exe -m desktop.launcher --headless
```

Keep the terminal open, use [the dashboard](http://127.0.0.1:8765/), and stop the server with Ctrl+C. Personal and native capture windows require the desktop launcher instead.

Optional environment variables: `LYRICFLOW_DATA_DIR` changes the data folder, `LYRICFLOW_PORT` changes the port, and `LYRICFLOW_USER_AGENT` sets the LRCLIB client identifier. `.env.example` is a reference; `.env` is **not loaded automatically**. If you change the port, update the extension and overlay URL too.

### Building the Windows app

After setup, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build.ps1
```

This builds the interface, runs Python unit/integration tests and packages the desktop app. Output: **`dist/v0.3.1/LyricFlow/LyricFlow.exe`**, alongside `_internal`, the extension, documentation and license notices. Keep the entire directory when distributing it.

The build script refuses to overwrite an existing EXE in its destination. Close that application and preserve its old folder under a different name before rebuilding. The release script also creates source/extension ZIP files and checksums under `release`; it does not automatically ZIP the complete app directory. Builds are unsigned; an installer and automatic updates are not implemented.

### Project layout

```text
backend/app/    API, lyrics providers, LRC parsing, playback clocks, cache, beat analysis
desktop/        Windows launcher, tray, personal and capture windows
extension/      Browser metadata bridge, tab capture and Web Audio
frontend/src/   Studio, translations, lyric transitions and visual effects
tests/          Unit, integration, extension and browser tests
scripts/        Setup, builds, packaging and diagnostics
docs/           Architecture, integration notes and verification reports
```

Stack: Python, FastAPI, SQLite, PySide6, TypeScript, Vite, Manifest V3 and Web Audio. More detail, in Russian: [Architecture](docs/ARCHITECTURE.md) · [Test results](docs/TEST-RESULTS.md) · [Known limitations](docs/KNOWN-LIMITATIONS.md).

## Limitations and license

LyricFlow is beta. Timed lyrics are not available for every song, and a recording may differ from the catalog version. DRM, closed players, site changes and browser background-tab restrictions can prevent detection or capture. Windows fallback depends on the metadata exposed by the player. Long gaming/streaming sessions and different hardware need further testing.

Effects use a separate rendering budget of up to 30 updates per second and 1280 × 720 pixels; text remains at the source resolution. This reduces decoration cost but does not guarantee smooth output when the computer is fully loaded.

Source code is licensed under **[MIT](LICENSE)**. See [third-party notices](docs/THIRD-PARTY.md) for dependencies, including Qt/PySide6. The code license does not grant rights to music or lyrics. Downloaded lyric caches are not included in this repository.
