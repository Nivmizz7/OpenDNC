# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import os

ROOT = Path(SPECPATH).resolve().parent
exe_name = os.environ.get("OPENDNC_EXE_NAME", "OpenDNC.exe")
app_name = Path(exe_name).stem
build_info = Path(
    os.environ.get("OPENDNC_BUILD_INFO", str(ROOT / "build" / "build_info.json"))
)

datas = [
    (str(ROOT / "config"), "config"),
    (str(ROOT / "assets"), "assets"),
]
if (ROOT / "OpenDNC.jpeg").is_file():
    datas.append((str(ROOT / "OpenDNC.jpeg"), "."))
if build_info.is_file():
    datas.append((str(build_info), "."))

icon_path = ROOT / "assets" / "app.ico"

a = Analysis(
    [str(ROOT / "packaging" / "entrypoint.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=app_name,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon_path) if icon_path.is_file() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=app_name,
)
