"""Small network helpers. Worker threads never access Tk widgets."""
import queue
import threading
import tkinter as tk
from tkinter import ttk
try:
    from .network_discovery import discover_devices, check_connection, charging_stations
    from .utils_ui import center_window, theme_native_widget
except ImportError:
    from network_discovery import discover_devices, check_connection, charging_stations
    from utils_ui import center_window, theme_native_widget


class TaskDialog:
    def __init__(self, parent, title):
        self.parent = parent
        self.previous_grab = parent.grab_current()
        self.win = tk.Toplevel(parent)
        self.win.withdraw()
        self.win.title(title)
        self.cancel = threading.Event()
        self.results = queue.Queue()
        self.running = False
        self.timer = None
        self.footer = ttk.Frame(self.win, padding=10)
        self.footer.pack(side='bottom', fill='x')
        self.body = ttk.Frame(self.win, padding=10)
        self.body.pack(fill='both', expand=True)
        self.status = tk.StringVar(master=self.win, value='Ready.')
        self.footer.columnconfigure(0, weight=1)
        status_label = ttk.Label(self.footer, textvariable=self.status, wraplength=430)
        status_label.grid(row=0, column=0, sticky='ew', pady=(0, 6))
        self.actions = ttk.Frame(self.footer)
        self.actions.grid(row=1, column=0, sticky='ew')
        self.close_button = ttk.Button(self.actions, text='Close', command=self.close)
        self.close_button.pack(side='right')
        self.footer.bind('<Configure>', lambda event: status_label.configure(
            wraplength=max(180, event.width - 20)), add='+')
        self.win.protocol('WM_DELETE_WINDOW', self.close)
        self.win.bind('<Escape>', lambda event: self.close())
        self.win.bind('<Destroy>', self._destroyed, add='+')
    def show(self, width=820, height=430):
        center_window(self.parent, self.win, width, height)
        self.win.deiconify()
        self.win.lift()
        self.win.grab_set()
        self.win.minsize(min(width, 420), min(height, 260))
    def start(self, action, done):
        if self.running:
            return
        self.running = True
        self.cancel.clear()
        self.status.set('Working…')
        def worker():
            try:
                self.results.put((True, action()))
            except ImportError:
                self.results.put((False, 'Bonjour component missing. Install the updated requirements or rebuild RBM.'))
            except Exception:
                self.results.put((False, 'Operation failed. Check the network interface, multicast access and firewall.'))
        threading.Thread(target=worker, daemon=True).start()
        def poll():
            self.timer = None
            if self.cancel.is_set():
                return
            try:
                ok, value = self.results.get_nowait()
            except queue.Empty:
                self.timer = self.win.after(80, poll)
                return
            self.running = False
            self.status.set('Finished.' if ok else value)
            done(value if ok else None)
        self.timer = self.win.after(80, poll)
    def _destroyed(self, event):
        if event.widget is self.win:
            self.cancel.set()
            if self.timer:
                self.win.after_cancel(self.timer)
                self.timer = None
    def close(self):
        self.cancel.set()
        self.win.destroy()
        try:
            if self.previous_grab is not None and self.previous_grab.winfo_exists():
                self.previous_grab.grab_set()
        except tk.TclError:
            pass


def open_discovery(parent, on_use):
    dialog = TaskDialog(parent, 'Discover devices — Bonjour')
    ttk.Label(dialog.body, text='Advertised devices on the local network. Verify the name and service before choosing an IP.', wraplength=720).pack(fill='x', pady=(0, 8))
    filters = ttk.Frame(dialog.body)
    filters.pack(fill='x', pady=(0, 8))
    ttk.Label(filters, text='Show:').pack(side='left', padx=(0, 8))
    filter_combo = ttk.Combobox(filters, state='readonly', values=('Charging stations', 'All services'), width=22)
    filter_combo.current(0); filter_combo.pack(side='left')
    cached_records = []
    frame = ttk.Frame(dialog.body)
    frame.pack(fill='both', expand=True)
    frame.rowconfigure(0, weight=1); frame.columnconfigure(0, weight=1)
    tree = ttk.Treeview(frame, columns=('name', 'ip', 'service', 'port'), show='headings', height=9)
    for key, label, width in [('name','Name',220),('ip','IP address',140),('service','Service',210),('port','Port',60)]:
        tree.heading(key, text=label); tree.column(key, width=width, minwidth=50)
    tree.grid(row=0, column=0, sticky='nsew')
    ttk.Scrollbar(frame, orient='vertical', command=tree.yview).grid(row=0, column=1, sticky='ns')
    scrollbar = frame.winfo_children()[-1]; tree.configure(yscrollcommand=scrollbar.set)
    horizontal = ttk.Scrollbar(frame, orient='horizontal', command=tree.xview)
    horizontal.grid(row=1, column=0, sticky='ew'); tree.configure(xscrollcommand=horizontal.set)
    actions = dialog.actions
    def render(_event=None):
        tree.delete(*tree.get_children())
        use_button.configure(state='disabled')
        rows = charging_stations(cached_records) if filter_combo.current() == 0 else cached_records
        for record in rows:
            tree.insert('', 'end', values=(record.name, record.address, record.service, record.port))
        if not cached_records:
            dialog.status.set('No announcements received. Check the local network and multicast access.')
        elif filter_combo.current() == 0:
            dialog.status.set(f'{len(rows)} station(s) found. All services shows {len(cached_records)} service address(es).')
        else:
            dialog.status.set(f'{len(rows)} service address(es) found.')
    filter_combo.bind('<<ComboboxSelected>>', render)
    def refresh():
        if dialog.running:
            return
        cached_records.clear()
        tree.delete(*tree.get_children())
        refresh_button.configure(state='disabled'); use_button.configure(state='disabled')
        filter_combo.configure(state='disabled')
        def done(records):
            refresh_button.configure(state='normal')
            filter_combo.configure(state='readonly')
            if records is not None:
                cached_records.extend(records)
                render()
        dialog.start(lambda: discover_devices(dialog.cancel), done)
    def use():
        selected = tree.selection()
        if not selected or dialog.running:
            return
        address = tree.item(selected[0], 'values')[1]
        dialog.close()
        on_use(address)
    refresh_button = ttk.Button(actions, text='Refresh', command=refresh); refresh_button.pack(side='left')
    use_button = ttk.Button(actions, text='Use this IP', command=use, state='disabled'); use_button.pack(side='right', padx=(0, 8))
    tree.bind('<<TreeviewSelect>>', lambda event: use_button.configure(state='normal' if tree.selection() and not dialog.running else 'disabled'))
    dialog.show(); refresh()
    dialog.tree = tree
    dialog.filter_combo = filter_combo
    return dialog


def open_diagnostic(parent, host, port, login=None):
    dialog = TaskDialog(parent, 'Connection diagnostic')
    ttk.Label(dialog.body, text=f'Target: {host}:{port}', wraplength=650).pack(fill='x')
    authenticate = tk.BooleanVar(master=dialog.win, value=False)
    ttk.Checkbutton(dialog.body, text='Test SSH login with saved credentials', variable=authenticate).pack(anchor='w', pady=8)
    ttk.Label(dialog.body, text='Login is optional and uses one attempt. Click Run diagnostic to start.',
              wraplength=650).pack(fill='x', pady=(0, 8))
    results = ttk.Frame(dialog.body)
    results.pack(fill='both', expand=True)
    results.rowconfigure(0, weight=1); results.columnconfigure(0, weight=1)
    text = tk.Text(results, height=6, wrap='word', state='disabled')
    theme_native_widget(text); text.grid(row=0, column=0, sticky='nsew')
    scrollbar = ttk.Scrollbar(results, orient='vertical', command=text.yview)
    scrollbar.grid(row=0, column=1, sticky='ns')
    text.configure(yscrollcommand=scrollbar.set)
    text.configure(state='normal')
    text.insert('1.0', 'No diagnostic has run yet. Click Run diagnostic below.')
    text.configure(state='disabled')
    def run():
        if dialog.running:
            return
        selected_login = login if authenticate.get() else None
        run_button.configure(state='disabled')
        def done(lines):
            run_button.configure(state='normal')
            text.configure(state='normal'); text.delete('1.0', 'end')
            text.insert('end', '\n\n'.join(lines) if lines is not None else dialog.status.get())
            text.configure(state='disabled')
        dialog.start(lambda: check_connection(host, port, dialog.cancel, selected_login), done)
    run_button = ttk.Button(dialog.actions, text='Run diagnostic', command=run)
    run_button.pack(side='right', padx=(0, 8))
    dialog.show(720, 410)
    return dialog
