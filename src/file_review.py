"""Review editor snapshots and prepare a unique remote backup before replacement."""
import difflib
import shlex
import uuid
from datetime import datetime, timezone
import tkinter as tk
from tkinter import ttk
try:
    from .utils_ui import center_window, theme_native_widget, mono_font
except ImportError:
    from utils_ui import center_window, theme_native_widget, mono_font


def backup_command(remote_path):
    suffix = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:12]
    backup = remote_path + '.rbm-backup-' + suffix
    source, target = shlex.quote(remote_path), shlex.quote(backup)
    command = f'if test -e {source}; then cp -p -- {source} {target}; else test ! -L {source}; fi'
    return command, backup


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
    ttk.Label(body, text='Save compares with the loaded editor snapshot; Save As shows the full new content. Existing remote files are backed up before upload.', wraplength=800).pack(fill='x', pady=(4, 8))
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
    def upload():
        close(); on_upload()
    ttk.Button(footer, text='Close', command=close).pack(side='right')
    if on_upload:
        ttk.Button(footer, text='Upload with backup', command=upload).pack(side='right', padx=8)
    window.protocol('WM_DELETE_WINDOW', close)
    window.bind('<Escape>', lambda event: close())
    center_window(parent, window, 950, 600)
    window.deiconify(); window.grab_set()
    return window
