"""Validate the actual Tk installation used to build and run the portable app."""
import json
from pathlib import Path
import sys


def inspect_tk():
    import tkinter
    root = tkinter.Tk()
    try:
        root.withdraw()
        return {
            'tcl_dir': str(root.tk.eval('info library')),
            'tk_dir': str(root.tk.eval('set tk_library')),
            'tcl_version': str(root.tk.eval('info patchlevel')),
            'tk_version': str(root.tk.eval('package present Tk')),
        }
    finally:
        root.destroy()


def build_paths():
    info = inspect_tk()
    for key, filename in (('tcl_dir', 'init.tcl'), ('tk_dir', 'tk.tcl')):
        if not (Path(info[key]) / filename).is_file():
            raise RuntimeError(f'{filename} is missing from the Python Tk installation. Use a standard Python 3.12 installation.')
    return info


def validate_bundle_files(root):
    root = Path(root)
    for relative in ('_tcl_data/init.tcl', '_tk_data/tk.tcl', '_tk_data/ttk/ttk.tcl'):
        if not (root / relative).is_file():
            raise RuntimeError('Portable Tk resource is missing: ' + relative)


def check_runtime():
    frozen = bool(getattr(sys, 'frozen', False))
    if frozen:
        validate_bundle_files(sys._MEIPASS)
    info = inspect_tk()
    if frozen:
        bundle = Path(sys._MEIPASS).resolve()
        for key in ('tcl_dir', 'tk_dir'):
            if not Path(info[key]).resolve().is_relative_to(bundle):
                raise RuntimeError('Tk used a library outside the portable folder: ' + key)
    return info


def write_check_report(path):
    try:
        report = dict(success=True, **check_runtime())
    except Exception as error:
        report = dict(success=False, error=str(error))
    Path(path).write_text(json.dumps(report, indent=2), encoding='utf-8')
    return 0 if report['success'] else 1


if __name__ == '__main__':
    # Used by build_rbm.ps1 before PyInstaller; no main application is loaded.
    print(json.dumps(build_paths()))
