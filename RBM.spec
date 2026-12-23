# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all
from pathlib import Path
import sys

datas = [('BorneCommander.ico', '.'), ('tools/simulator/rbm_local_evse_simulator.py', 'tools/simulator')]
binaries = []
hiddenimports = ['tk_runtime', 'network_discovery', 'network_tools_ui', 'file_review', 'PIL._tkinter_finder', 'machines_ui', 'machine_profiles', 'runtime_paths', 'diagnostic_capture', 'debug_logs', 'energy_manager', 'gridcodes_migrator', 'gridcodes_migration_ui', 'network_config', 'plink_backend', 'setpoint_validation', 'ssh_manager', 'test_sequence']
tmp_ret = collect_all('ttkbootstrap')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('reportlab')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('paramiko')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

tmp_ret = collect_all('zeroconf')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

# Standard Windows Python installations contain script-based Tcl/Tk libraries.
# Collect from the actual Tk interpreter even if automatic hook discovery misses Tk.
if sys.platform == 'win32':
    sys.path.insert(0, str(Path(SPECPATH) / 'src'))
    from tk_runtime import build_paths
    tk_paths = build_paths()
    datas += [(tk_paths['tcl_dir'], '_tcl_data'), (tk_paths['tk_dir'], '_tk_data')]


a = Analysis(
    ['src/RemoteBorneManager.py'],
    pathex=[str(Path(SPECPATH) / 'src')],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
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
    name='RBM',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['BorneCommander.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='RBM',
)
