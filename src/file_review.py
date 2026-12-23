"""Review editor snapshots and optionally save a local backup before replacement."""
import difflib
import json
import posixpath
import re
import shutil
import tempfile
from pathlib import Path
from datetime import datetime, timezone
import tkinter as tk
from tkinter import ttk
try:
    from .utils_ui import center_window, theme_native_widget, mono_font
except ImportError:
    from utils_ui import center_window, theme_native_widget, mono_font


def save_local_review(export_root, host, port, remote_path, after, download=None):
    """Keep exact original bytes locally; a failed download never leaves a partial backup."""
    parent = Path(export_root) / 'review'
    parent.mkdir(parents=True, exist_ok=True)
    host_label = re.sub(r'[^a-zA-Z0-9._-]', '_', host)[:60] or 'device'
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    folder = Path(tempfile.mkdtemp(prefix=stamp + '_' + host_label + '_', dir=parent))
    try:
        before = ''
        if download is not None:
            name = re.sub(r'[^a-zA-Z0-9._-]', '_', posixpath.basename(remote_path))[:100] or 'file'
            original = folder / ('original-' + name)
            result = download(str(original))
            if not result.get('success') or not original.is_file():
                raise RuntimeError('Unable to download the original file. No upload was started.')
            before = original.read_bytes().decode('utf-8', errors='replace')
        (folder / 'review.diff').write_text(unified_changes(before, after, remote_path), encoding='utf-8')
        (folder / 'edited.txt').write_text(after, encoding='utf-8', newline='\n')
        (folder / 'context.json').write_text(json.dumps(dict(host=host, port=port,
            remote_path=remote_path, captured_utc=stamp, original_saved=download is not None),
            ensure_ascii=False, indent=2), encoding='utf-8')
        return folder
    except Exception:
        shutil.rmtree(folder)
        raise


def unified_changes(before, after, remote_path):
    limit = 250000
    before_lines = before[:limit].splitlines(keepends=True)
    after_lines = after[:limit].splitlines(keepends=True)
    truncated = len(before) > limit or len(after) > limit or len(before_lines) > 5000 or len(after_lines) > 5000
    lines = difflib.unified_diff(before_lines[:5000], after_lines[:5000],
                                 fromfile='Loaded: ' + remote_path, tofile='Edited: ' + remote_path)
    result = ''.join(line if line.endswith('\n') else line + '\n\\ No newline at end of file\n' for line in lines)
    if not result:
        result = 'No text changes in the displayed snapshot.\n'
    if truncated:
        result = 'PREVIEW LIMITED to 250,000 characters / 5,000 lines; the full file will be uploaded.\n\n' + result
    return result


def open_review(parent, remote_path, before, after, on_upload=None):
    window = tk.Toplevel(parent)
    window.withdraw(); window.title('Review changes')
    previous = parent.grab_current()
    body = ttk.Frame(window, padding=10); body.pack(fill='both', expand=True)
    ttk.Label(body, text=remote_path, wraplength=800).pack(fill='x')
    ttk.Label(body, text='Save compares with the loaded editor snapshot; Save As shows the full new content. Local backup is optional; no backup file is created on the device.', wraplength=800).pack(fill='x', pady=(4, 8))
    footer = ttk.Frame(body); footer.pack(side='bottom', fill='x', pady=(8, 0))
    frame = ttk.Frame(body); frame.pack(fill='both', expand=True)
    frame.rowconfigure(0, weight=1); frame.columnconfigure(0, weight=1)
    text = tk.Text(frame, wrap='none', font=mono_font(parent, 10))
    theme_native_widget(text); text.grid(row=0, column=0, sticky='nsew')
    vertical = ttk.Scrollbar(frame, orient='vertical', command=text.yview)
    vertical.grid(row=0, column=1, sticky='ns')
    horizontal = ttk.Scrollbar(frame, orient='horizontal', command=text.xview)
    horizontal.grid(row=1, column=0, sticky='ew')
    text.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    text.insert('1.0', unified_changes(before, after, remote_path)); text.configure(state='disabled')
    def close():
        window.destroy()
        if previous is not None and previous.winfo_exists():
            previous.grab_set()
    keep_backup = tk.BooleanVar(master=window, value=True)
    footer.columnconfigure(0, weight=1)
    if on_upload:
        ttk.Checkbutton(footer, text='Save backup and review in export/review', variable=keep_backup).grid(row=0, column=0, sticky='w', pady=(0, 8))
    actions = ttk.Frame(footer)
    actions.grid(row=1, column=0, sticky='ew')
    def upload():
        selected = keep_backup.get()
        close(); on_upload(selected)
    ttk.Button(actions, text='Close', command=close).pack(side='right')
    if on_upload:
        ttk.Button(actions, text='Upload', command=upload).pack(side='right', padx=8)
    window.protocol('WM_DELETE_WINDOW', close)
    window.bind('<Escape>', lambda event: close())
    center_window(parent, window, 950, 600)
    window.minsize(min(600, window.winfo_width()), min(300, window.winfo_height()))
    window.deiconify(); window.grab_set()
    return window
