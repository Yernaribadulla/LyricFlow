# PyInstaller one-folder build; keep QtWebEngineProcess and resources alongside executable.
from PyInstaller.utils.hooks import collect_submodules

hidden = collect_submodules('uvicorn') + collect_submodules('winrt')
a = Analysis(['desktop/launcher.py'], pathex=['.'], binaries=[],
    datas=[('frontend/dist', 'frontend/dist'), ('extension/translations.json', 'extension')], hiddenimports=hidden,
    hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=['tkinter', 'pytest', 'playwright'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='LyricFlow', debug=False,
    bootloader_ignore_signals=False, strip=False, upx=False, console=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='LyricFlow')
