"""Compact V18 machine selector above independent legacy RBM workspaces."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import tkinter as tk
import threading
import queue
import uuid
from tkinter import messagebox
import ttkbootstrap as ttk

try:
    from .machine_profiles import MachineProfile, ProfileStore, session_config
    from .utils_ui import apply_window_icon, center_window, ui_font, ScrollableFrame
except ImportError:
    from machine_profiles import MachineProfile, ProfileStore, session_config
    from utils_ui import apply_window_icon, center_window, ui_font, ScrollableFrame


class SessionPane(ttk.Frame):
    """Widget owner per session, sharing only the Tk interpreter and theme.

    Legacy dialogs remain children of this frame, so closing one session cannot
    destroy another session's editor, capture or SSH queue.
    """
    def __init__(self, master, shell, identity, changed):
        super().__init__(master)
        self._rbm_surface_themed = True
        self.shell = shell
        self.identity = identity
        self.changed = changed
        self.style = shell.style
        self.menu = None
        self.connection_pending = True
        self._timers = set()
        self._destroying = False
        self._dispatch = queue.Queue()
        self._dispatch_handles = {}
        self._pump = self.shell.after(20, self._drain_dispatch)

    def connection_event(self, event_type):
        if event_type in ('connected', 'reconnected', 'disconnected'):
            self.connection_pending = False
        elif event_type == 'reconnecting':
            self.connection_pending = True

    def title(self, text=None):
        return self.identity

    def geometry(self, _value=None):
        return f'{self.winfo_width()}x{self.winfo_height()}+0+0'

    def minsize(self, *_):
        return (1, 1)

    def protocol(self, *_):
        pass

    def attributes(self, *args):
        return self.shell.attributes(*args)

    def iconbitmap(self, *args, **kwargs):
        return self.shell.iconbitmap(*args, **kwargs)

    def configure(self, cnf=None, **kwargs):
        if 'menu' in kwargs:
            self.menu = kwargs.pop('menu')
            self.changed()
        return super().configure(cnf, **kwargs)

    config = configure

    def winfo_exists(self):
        if threading.current_thread() is not threading.main_thread():
            return not self._destroying
        return super().winfo_exists()

    def _drain_dispatch(self):
        if self._destroying:
            return
        # All Tk timer creation happens on its owning UI thread, including
        # builds of Tcl without cross-thread timer support.
        for _ in range(100):
            try:
                token, ms, func, args = self._dispatch.get_nowait()
            except queue.Empty:
                break
            if token not in self._dispatch_handles:
                continue
            def invoke(token=token, func=func, args=args):
                self._dispatch_handles.pop(token, None)
                if not self._destroying:
                    func(*args)
            self._dispatch_handles[token] = self.after(ms, invoke)
        self._pump = self.shell.after(20, self._drain_dispatch)

    def after(self, ms, func=None, *args):
        if self._destroying:
            return None
        if threading.current_thread() is not threading.main_thread():
            if func is None:
                raise RuntimeError('Blocking Tk waits are only supported on the UI thread.')
            token = 'dispatch-' + uuid.uuid4().hex
            self._dispatch_handles[token] = None
            self._dispatch.put((token, ms, func, args))
            return token
        if func is None:
            return super().after(ms)
        timer = None
        def invoke():
            self._timers.discard(timer)
            if not self._destroying:
                func(*args)
        timer = super().after(ms, invoke)
        self._timers.add(timer)
        return timer

    def after_cancel(self, timer):
        if timer is None:
            return
        if str(timer).startswith('dispatch-'):
            timer = self._dispatch_handles.pop(timer, None)
            if timer is None:
                return
        self._timers.discard(timer)
        return super().after_cancel(timer)

    def destroy(self):
        if self._destroying:
            return
        self._destroying = True
        self.shell.after_cancel(self._pump)
        self._dispatch_handles.clear()
        for timer in tuple(self._timers):
            try:
                self.after_cancel(timer)
            except tk.TclError:
                pass
        self._timers.clear()
        super().destroy()


class MachinesWorkspace:
    def __init__(self, config, profile_path, app_factory):
        self.config = config
        self.app_factory = app_factory
        self.store = ProfileStore(profile_path)
        self.root = ttk.Window(themename='flatly')
        self.root.title('Remote Borne Control Interface — V18')
        apply_window_icon(self.root)
        self.root.minsize(1000, 650)
        center_window(None, self.root, int(self.root.winfo_screenwidth() * .95), int(self.root.winfo_screenheight() * .96))
        ssh = config['SSH']
        self.current_profile = MachineProfile(
            id='session_' + uuid.uuid4().hex, name='Current session', host=ssh.get('host', ''),
            username=ssh.get('username', 'root'), password=ssh.get('password', ''),
            port=ssh.getint('port', 22))
        self.sessions = {}
        self._building_session = False
        self.profiles = []
        self._selected_profile_id = None
        self._profile_ids = []
        self._closing = False
        self._profile_error = None
        self._timer = None
        self._build()
        try:
            self.profiles = self.store.load()
            # Import the old connection only once, without touching config.ini.
            if not self.store.path.exists():
                ssh = config['SSH']
                if ssh.get('host', '').strip():
                    profile = MachineProfile.new(name='Current machine', host=ssh['host'].strip(),
                        username=ssh.get('username', 'root'), password=ssh.get('password', ''),
                        port=ssh.getint('port', 22))
                    self.store.save([profile])
                    self.profiles = [profile]
        except (OSError, ValueError) as exc:
            self._profile_error = str(exc)
            self.root.after_idle(lambda: messagebox.showerror('Machines', self._profile_error, parent=self.root))
        self.refresh_profiles()
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.bind('<Control-f>', self._find, add='+')
        self.root.bind_all('<Map>', self._identify_window, add='+')
        self._poll()

    def _build(self):
        self.selector_rows = []
        self.view = ttk.Frame(self.root)
        self.view.pack(fill='both', expand=True)
        self.view.columnconfigure(0, weight=1)
        self.view.rowconfigure(0, weight=1)
    def _create_selector(self, parent):
        # A native highlight draws all four edges on Windows as well as Linux;
        # ttk Frame themes can omit their border element entirely.
        row = tk.Frame(parent, borderwidth=0, highlightthickness=1)
        def style_frame(_event=None):
            style = ttk.Style()
            border = '#738496' if style.theme.type == 'light' else '#8495a6'
            row.configure(background=style.colors.bg, highlightbackground=border,
                          highlightcolor=border)
        style_frame()
        row.bind('<<ThemeChanged>>', style_frame, add='+')
        row.columnconfigure(0, weight=1)
        selection = ttk.Frame(row)
        selection.grid(row=0, column=0, sticky='ew', padx=12, pady=6)
        selection.columnconfigure(1, weight=1)
        family, size, _ = ui_font(parent, 9)
        ttk.Label(selection, text='Machines', font=(family, size, 'bold')).grid(row=0, column=0, padx=(0, 10))
        row.profile_combo = ttk.Combobox(selection, state='readonly', width=44)
        selection.columnconfigure(1, minsize=100)
        row.profile_combo.grid(row=0, column=1, sticky='ew')
        row.profile_combo.bind('<<ComboboxSelected>>', self._selection_changed)
        row.profile_combo.bind('<Return>', self.connect_selected)
        row.connect_button = ttk.Button(selection, text='Connect', command=self.connect_selected,
                                       bootstyle='primary', padding=(8, 3))
        row.connect_button.grid(row=0, column=2, padx=(8, 0))
        ttk.Separator(selection, orient='vertical').grid(row=0, column=3, sticky='ns', padx=12, pady=4)
        row.add_button = ttk.Button(selection, text='+ Add', command=self.add_profile, padding=(8, 3))
        row.add_button.grid(row=0, column=4)
        row.edit_button = ttk.Button(selection, text='Edit', command=self.edit_selected, padding=(8, 3))
        row.edit_button.grid(row=0, column=5, padx=(6, 0))
        row.delete_button = ttk.Button(selection, text='Delete', command=self.delete_selected, padding=(8, 3))
        row.delete_button.grid(row=0, column=6, padx=(6, 0))
        self.selector_rows.append(row)
        def removed(event):
            if event.widget is row and row in self.selector_rows:
                self.selector_rows.remove(row)
        row.bind('<Destroy>', removed, add='+')
        return row

    def _embed_selector(self, header, pane):
        row = self._create_selector(header)
        pane.machine_selector = row
        # Legacy panels may scroll horizontally at high DPI. Keep this compact
        # selector sized to the viewport rather than their larger minimum width.
        row.grid_propagate(False)
        row.grid(row=1, column=0, columnspan=3, sticky='w', pady=(4, 0))
        row._fit_pending = None
        def fit():
            row._fit_pending = None
            if row.winfo_exists():
                height = max(child.winfo_reqheight() for child in row.winfo_children()) + 16
                row.configure(width=max(250, pane.winfo_width() - 40), height=height)
        def request_fit(_event=None):
            if row._fit_pending is None:
                row._fit_pending = pane.after_idle(fit)
        binding = pane.bind('<Configure>', request_fit, add='+')
        row.bind('<Map>', request_fit, add='+')
        row.bind('<<ThemeChanged>>', request_fit, add='+')
        descendants = list(row.winfo_children())
        while descendants:
            child = descendants.pop()
            child.bind('<Configure>', request_fit, add='+')
            descendants.extend(child.winfo_children())
        def cleanup(event):
            if event.widget is row:
                pane.unbind('<Configure>', binding)
                if row._fit_pending is not None:
                    pane.after_cancel(row._fit_pending)
        row.bind('<Destroy>', cleanup, add='+')
        request_fit()
        self.refresh_profiles(activate=False)

    @property
    def bar(self):
        session = self.active_session()
        return session['pane'].machine_selector

    @property
    def profile_combo(self):
        return self.bar.profile_combo

    @property
    def connect_button(self):
        return self.bar.connect_button

    @property
    def edit_button(self):
        return self.bar.edit_button

    def available_profiles(self):
        if not self.profiles or self.current_profile.id in self.sessions:
            return [self.current_profile] + self.profiles
        return list(self.profiles)

    def selected(self):
        return next((p for p in self.available_profiles() if p.id == self._selected_profile_id), None)

    def select_profile(self, identifier):
        """Switch the visible target only; never reconnect an existing session."""
        if identifier not in self._profile_ids:
            return
        self._selected_profile_id = identifier
        self.refresh_profiles()

    def _selection_changed(self, _event=None):
        combo = _event.widget if _event is not None else self.profile_combo
        index = combo.current()
        if 0 <= index < len(self._profile_ids):
            self.select_profile(self._profile_ids[index])

    def refresh_profiles(self, activate=True):
        profiles = self.available_profiles()
        identifiers = [p.id for p in profiles]
        if self._selected_profile_id not in identifiers:
            self._selected_profile_id = identifiers[0] if identifiers else None
        self._profile_ids = identifiers
        labels = []
        for profile in profiles:
            session = self.sessions.get(profile.id)
            if session:
                app = session['app']
                state = 'Simulation' if app._simulation_mode else ('Connected' if app.connected else 'Disconnected')
                host, port = app.host, app.port
            else:
                host, port, state = profile.host, profile.port, 'Disconnected'
            endpoint = f'{host}:{port}' if host else 'Not configured'
            labels.append(f'{profile.name} — {endpoint} · {state}')
        state = 'normal' if self.selected() else 'disabled'
        for row in self.selector_rows:
            if tuple(row.profile_combo.cget('values')) != tuple(labels):
                row.profile_combo.configure(values=labels)
            if self._selected_profile_id:
                row.profile_combo.current(identifiers.index(self._selected_profile_id))
            else:
                row.profile_combo.set('Add machine')
            row.connect_button.configure(state=state)
            row.edit_button.configure(state=state)
            row.delete_button.configure(state='normal' if self.selected() and self.selected().id != self.current_profile.id else 'disabled')
        if activate:
            self._activate()

    def _editable_session(self, identifier):
        session = self.sessions.get(identifier)
        if not session:
            return True
        app = session['app']
        return (not app.connected and not app.ssh._reconnect_in_progress
                and not session['pane'].connection_pending and not self._busy(app))

    def _dispose_session(self, identifier):
        session = self.sessions.pop(identifier, None)
        if session:
            session['app'].on_exit(close_session=False)
            session['tab'].destroy()

    def _save(self, profiles):
        if self._profile_error:
            messagebox.showerror('Machines', self._profile_error, parent=self.root)
            return False
        profiles = list(profiles)
        updated = {p.id: p for p in profiles}
        affected = [identifier for identifier, session in self.sessions.items()
                    if identifier != self.current_profile.id and updated.get(identifier) != session['profile']]
        if any(not self._editable_session(identifier) for identifier in affected):
            messagebox.showinfo('Machines', 'Disconnect the machine and finish its operations before editing or deleting its profile.', parent=self.root)
            return False
        try:
            self.store.save(profiles)
        except (OSError, ValueError) as exc:
            messagebox.showerror('Unable to save', str(exc), parent=self.root)
            return False
        for identifier in affected:
            self._dispose_session(identifier)
        self.profiles = profiles
        self.refresh_profiles()
        return True

    def add_profile(self):
        self._edit(None)

    def edit_selected(self):
        profile = self.selected()
        if profile:
            self._edit(profile)

    def _edit(self, profile, discovered_host=None):
        adding = profile is None or profile.id == self.current_profile.id
        if not adding and not self._editable_session(profile.id):
            messagebox.showinfo('Machines', 'Disconnect this machine and finish its operations before editing its profile.', parent=self.root)
            return
        win = tk.Toplevel(self.root)
        win.withdraw()
        win.title('Edit machine' if profile else 'Add machine')
        apply_window_icon(win)
        win.transient(self.root)
        shell = ttk.Frame(win, padding=12)
        shell.pack(fill='both', expand=True)
        shell.columnconfigure(0, weight=1)
        shell.rowconfigure(0, weight=1)
        scroll = ScrollableFrame(shell, horizontal=False)
        scroll.grid(row=0, column=0, sticky='nsew')
        frame = ttk.Labelframe(scroll.content, text='Connection settings', padding=10)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(1, weight=1)
        win._rbm_profile_form = frame
        win._rbm_profile_scroll = scroll
        values = {}
        initial = dict(name='', host='', port='22', username='root', password='') if not profile else dict(name=profile.name, host=profile.host, port=str(profile.port), username=profile.username, password=profile.password)
        if discovered_host is not None:
            initial['host'] = discovered_host
        labels = dict(name='Name', host='IP address / hostname', port='Port', username='Username', password='Password')
        for row, key in enumerate(initial):
            ttk.Label(frame, text=labels[key]).grid(row=row, column=0, sticky='w', padx=(0, 10), pady=4)
            values[key] = tk.StringVar(master=win, value=initial[key])
            entry = ttk.Entry(frame, textvariable=values[key], width=34, show='•' if key == 'password' else '')
            entry.grid(row=row, column=1, sticky='ew', pady=4)
            if key == 'name':
                entry.focus_set()
        def discover():
            try:
                from .network_tools_ui import open_discovery
            except ImportError:
                from network_tools_ui import open_discovery
            open_discovery(win, lambda address: values['host'].set(address))
        ttk.Button(frame, text='Discover devices…', command=discover, padding=(8, 3)).grid(row=5, column=1, sticky='e', pady=(6, 0))
        hint = ttk.Label(frame, text='Changing the IP keeps the other settings.', bootstyle='secondary', wraplength=420)
        hint.grid(row=6, column=0, columnspan=2, sticky='w', pady=8)
        frame.bind('<Configure>', lambda event: hint.configure(wraplength=max(180, event.width - 4)), add='+')
        def save():
            try:
                fields = {key: value.get() for key, value in values.items()}
                fields['port'] = int(fields['port'])
                for key in ('name', 'host', 'username'):
                    fields[key] = fields[key].strip()
                changed = MachineProfile.new(**fields) if adding else replace(profile, **fields).validate()
            except ValueError:
                messagebox.showerror('Invalid profile', 'Check the name, address, port (1–65535) and username. Each field must fit on a single line.', parent=win)
                return
            updated = self.profiles + [changed] if adding else [changed if p.id == changed.id else p for p in self.profiles]
            if self._save(updated):
                self.select_profile(changed.id)
                win.destroy()
        ttk.Separator(shell).grid(row=1, column=0, sticky='ew', pady=(8, 0))
        actions = ttk.Frame(shell)
        actions.grid(row=2, column=0, sticky='e', pady=(8, 0))
        win._rbm_profile_actions = actions
        ttk.Button(actions, text='Close', command=win.destroy, padding=(8, 3)).pack(side='left', padx=(0, 6))
        ttk.Button(actions, text='Save', command=save, bootstyle='primary', padding=(8, 3)).pack(side='left')
        win.update_idletasks()
        width = max(490, frame.winfo_reqwidth() + 48, actions.winfo_reqwidth() + 32)
        height = frame.winfo_reqheight() + actions.winfo_reqheight() + 48
        win.minsize(max(360, actions.winfo_reqwidth() + 32), 240)
        center_window(self.root, win, width, height)
        win.bind('<Escape>', lambda _event: win.destroy())
        win.bind('<Control-s>', lambda _event: save())
        win.deiconify()
        win.lift()
        win.grab_set()

    def delete_selected(self):
        profile = self.selected()
        if not profile or profile.id == self.current_profile.id:
            return
        if not self._editable_session(profile.id):
            messagebox.showinfo('Machines', 'Disconnect this machine and finish its operations before deleting its profile.', parent=self.root)
            return
        if messagebox.askyesno('Delete', f'Delete the profile “{profile.name}”?', parent=self.root):
            self._save([p for p in self.profiles if p.id != profile.id])

    def connect_selected(self, _event=None):
        profile = self.selected()
        if profile:
            self.open_profile(profile)
        return 'break'

    def open_profile(self, profile):
        self.select_profile(profile.id)
        session = self.sessions.get(profile.id)
        if session and not session['app'].connected and not session['pane'].connection_pending and not session['app'].ssh._reconnect_in_progress:
            session['pane'].connection_pending = True
            session['app'].force_reconnect()

    def _create_session(self, profile):
        # Construct the complete classic interface without sending SSH traffic.
        self._building_session = True
        tab = ttk.Frame(self.view)
        tab.grid(row=0, column=0, sticky='nsew')
        pane = SessionPane(tab, self.root, profile.name, self._activate)
        pane.pack(fill='both', expand=True)
        pane.edit_profile = lambda discovered_host=None: self._edit(profile, discovered_host)
        pane.build_machine_selector = lambda header: self._embed_selector(header, pane)
        try:
            app = self.app_factory(session_config(self.config, profile), root=pane, auto_connect=False)
        except Exception:
            partial = getattr(pane, 'session_app', None)
            if partial is not None:
                for name, method in (('ssh_queue', 'stop'), ('ssh', 'close')):
                    resource = getattr(partial, name, None)
                    if resource:
                        try:
                            getattr(resource, method)()
                        except Exception:
                            pass
                partial._closing = True
            pane.destroy()
            tab.destroy()
            self._building_session = False
            messagebox.showerror('Unable to open session', 'Unable to open this session. Check the configuration and SSH tools.', parent=self.root)
            return
        self._building_session = False
        self.sessions[profile.id] = dict(app=app, tab=tab, pane=pane, profile=profile)
        # Never route a session's network editor to the shared legacy config.ini.
        pane.on_close = lambda: self.close()
        return self.sessions[profile.id]

    def active_session(self):
        return self.sessions.get(self._selected_profile_id)

    def _activate(self, _event=None):
        if self._building_session:
            return
        session = self.active_session()
        if not session:
            profile = self.selected()
            if profile:
                session = self._create_session(profile)
        if not session:
            return
        for other in self.sessions.values():
            if other is not session and other['tab'].winfo_manager():
                other['tab'].grid_remove()
        if not session['tab'].winfo_manager():
            session['tab'].grid(row=0, column=0, sticky='nsew')
        self.root.configure(menu=session['pane'].menu or '')
        app = session['app']
        simulation = ' — SIMULATION' if app._simulation_mode else ''
        self.root.title(f"RBM V18 — {session['profile'].name} — {app.host}:{app.port}{simulation}")

    def _identify_window(self, event):
        window = event.widget
        if not isinstance(window, tk.Toplevel):
            return
        owner = window.master
        while owner is not None and not isinstance(owner, SessionPane):
            owner = getattr(owner, 'master', None)
        if owner is not None:
            session = next((s for s in self.sessions.values() if s['pane'] is owner), None)
            if session and not getattr(window, '_rbm_target_labelled', False):
                app = session['app']
                window.title(f"{window.title()} — {session['profile'].name} [{app.host}:{app.port}]")
                window._rbm_target_labelled = True

    def _find(self, event):
        session = self.active_session()
        if session:
            return session['app']._focus_file_find(event)

    def _busy(self, app):
        return (getattr(app, '_sequence_modal_open', False)
                or getattr(app, '_file_transfer_active', False)
                or app._scp_lock.locked() or not app._ssh_queue_is_idle())

    def close_session(self, identifier):
        session = self.sessions.get(identifier)
        if not session:
            return True
        if self._busy(session['app']):
            messagebox.showinfo('Session busy', 'Finish the command, transfer or sequence before closing this session.', parent=self.root)
            return False
        self._dispose_session(identifier)
        if identifier == self._selected_profile_id and self.sessions:
            self._selected_profile_id = next(iter(self.sessions))
        self.refresh_profiles()
        return True

    def close_active(self):
        session = self.active_session()
        if session:
            self.close_session(session['profile'].id)

    def _poll(self):
        if self._closing:
            return
        self.refresh_profiles()
        self._timer = self.root.after(500, self._poll)

    def close(self):
        if any(self._busy(s['app']) for s in self.sessions.values()):
            messagebox.showinfo('Session busy', 'Finish operations and sequences before closing RBM.', parent=self.root)
            return
        self._closing = True
        if self._timer:
            self.root.after_cancel(self._timer)
        for session in list(self.sessions.values()):
            session['app'].on_exit(close_session=False)
        self.sessions.clear()
        self.root.after(150, self.root.destroy)
