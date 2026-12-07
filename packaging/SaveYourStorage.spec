# -*- mode: python ; coding: utf-8 -*-


from pathlib import Path
import sys
import zipfile
from PyInstaller.utils.hooks.tcl_tk import tcltk_info

ROOT = Path(SPECPATH).resolve().parent
python_version = (ROOT / ".python-version").read_text(encoding="utf-8").strip()
if ".".join(map(str, sys.version_info[:3])) != python_version or sys.maxsize <= 2**32:
    raise SystemExit(f"Compila con Python {python_version} a 64 bit.")
if not tcltk_info.available:
    raise SystemExit("La build richiede un'installazione Python con i dati Tcl/Tk completi.")

# On Windows the Tcl/Tk 9 runtime can mount external ZIP libraries. Collect
# their scripts explicitly because PyInstaller treats zipfs paths as embedded.
tcl_tk_datas = []
for library, source, entry in (
    ("tcl", tcltk_info.tcl_data_dir, "init.tcl"),
    ("tk", tcltk_info.tk_data_dir, "tk.tcl"),
):
    if source and Path(source, entry).is_file():
        continue
    archive = next((Path(sys.base_prefix) / "tcl").glob(f"lib{library}[0-9]*.zip"), None)
    if not archive:
        raise SystemExit(f"Dati {library} non trovati nell'installazione Python.")
    target = Path(workpath) / "tcl-tk-libraries"
    with zipfile.ZipFile(archive) as package:
        package.extractall(target)
    scripts = target / f"{library}_library"
    if not (scripts / entry).is_file():
        raise SystemExit(f"File {entry} non trovato nelle risorse {library}.")
    tcl_tk_datas.append((str(scripts), f"_{library}_data"))

a = Analysis(
    [str(ROOT / "server.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[(str(ROOT / name), destination) for name, destination in (
        ("web", "web"), ("assets", "assets"), ("LICENSE", "."),
        ("THIRD-PARTY-NOTICES", "."), ("PRIVACY.md", "."),
    )] + tcl_tk_datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe_options = dict(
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
    icon=str(ROOT / "assets" / "icon.ico"),
)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SaveYourStorage",
    **exe_options,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='SaveYourStorage',
)

standalone = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="SaveYourStorage-Standalone",
    **exe_options,
)

