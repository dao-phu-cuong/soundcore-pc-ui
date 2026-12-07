# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = [
    ("openscq30-cli.exe", "."),
    ("app/web", "app/web"),
    ("app/assets", "app/assets"),
]
binaries = []
hiddenimports = [
    "pystray._win32",
    "PIL._tkinter_finder",
    "bottle",
    "proxy_tools",
    "clr",
]

for pkg in ("webview", "pythonnet", "clr_loader"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

hiddenimports += collect_submodules("pystray")

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "customtkinter",
        "matplotlib",
        "numpy",
        "scipy",
        "pandas",
        "aiohttp",
        "pytest",
        "unittest",
        "PyQt5",
        "PyQt6",
        "PySide6",
        "gi",
        "gtk",
        "qtpy",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="SoundcorePC",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=["vcruntime140.dll", "python312.dll", "WebView2Loader.dll", "openscq30-cli.exe"],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="app/assets/soundcore_pc.ico",
    version="version_info.txt",
)
