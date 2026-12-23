#!/usr/bin/env python3
"""Offline V18 integration: two real UI instances, queues and isolated dialogs.

Run with DISPLAY set (Xvfb is sufficient). No charger is contacted.
"""
import argparse
import configparser
from pathlib import Path
import sys
import tempfile
import tkinter as tk
import ttkbootstrap as ttk
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.machine_profiles import MachineProfile
from src.machines_ui import MachinesWorkspace
from src.RemoteBorneManager import RemoteBorneApp


def run(scale=1.3333):
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(ROOT / 'config/config.example.ini')
    cfg['SSH']['host'] = ''
    errors = []
    with tempfile.TemporaryDirectory() as directory, patch('src.RemoteBorneManager.SSHManager.start') as initial_connect, patch('src.RemoteBorneManager.SSHManager.force_reconnect'), patch('src.machines_ui.messagebox.showerror', side_effect=lambda *a, **k: errors.append(a)):
        root = ttk.Window(themename='flatly')
        root.tk.call('tk', 'scaling', scale)
        with patch('src.machines_ui.ttk.Window', return_value=root):
            workspace = MachinesWorkspace(cfg, Path(directory) / 'machines.ini', RemoteBorneApp)
        workspace.root.report_callback_exception = lambda *args: errors.append(args)
        def settle(ms=100):
            workspace.root.after(ms, workspace.root.quit)
            workspace.root.mainloop()
        def audit_profile_dialog(dialog):
            def visible(widget):
                assert widget.winfo_ismapped()
                left, top = widget.winfo_rootx(), widget.winfo_rooty()
                right, bottom = left + widget.winfo_width(), top + widget.winfo_height()
                parent = widget.master
                while parent is not None:
                    assert left >= parent.winfo_rootx() and top >= parent.winfo_rooty()
                    assert right <= parent.winfo_rootx() + parent.winfo_width() + 1
                    assert bottom <= parent.winfo_rooty() + parent.winfo_height() + 1
                    if parent is dialog:
                        break
                    parent = parent.master
            original = dialog.geometry()
            buttons = dialog._rbm_profile_actions.winfo_children()
            assert {str(button.cget('text')) for button in buttons} == {'Close', 'Save'}
            fields = [child for child in dialog._rbm_profile_form.winfo_children() if child.winfo_class() == 'TEntry']
            # Natural startup size and a small manually resized window must
            # both retain real, clickable Save/Close controls in their footer.
            for geometry in (original, f'{dialog.winfo_width()}x280'):
                dialog.geometry(geometry); settle()
                for button in buttons:
                    visible(button)
                for field in fields:
                    field.focus_force(); settle()
                    visible(field)
                    for button in buttons:
                        visible(button)
            dialog.geometry(original); settle()

        # Full legacy UI and menus exist before any profile/SSH connection.
        startup = workspace.active_session()['app']
        initial_connect.assert_not_called()
        assert not startup.connected
        assert startup.file_list.winfo_exists() and startup.btn_send_power.winfo_exists()
        menu = startup.root.menu
        menu_labels = [menu.entrycget(index, 'label') for index in range(menu.index('end') + 1) if menu.type(index) == 'cascade']
        assert menu_labels == ['File', 'View', 'Debug', 'Tools', 'Energy', 'Network', 'Terminal', 'Tests', 'Help']
        assert startup.simulator_menu.entrycget(0, 'state') != 'disabled'
        with patch.object(workspace, 'close') as exit_application:
            startup.file_menu.invoke('Exit')
            exit_application.assert_called_once()
        assert startup.root.machine_selector.delete_button.winfo_exists()
        simulator = Mock()
        with patch.object(startup, '_load_simulator_module', return_value=simulator), patch('src.RemoteBorneManager.messagebox.askyesno', return_value=True):
            # Invoke the actual menu command bound by the existing application.
            startup.simulator_menu.invoke(0); settle()
            simulator.LocalSshServer.return_value.start.assert_called_once()
            assert startup._simulation_mode and startup.host == '127.0.0.1' and startup.port == 2222
            startup.stop_local_simulator(); settle()
            simulator.LocalSshServer.return_value.stop.assert_called_once()
            assert not startup._simulation_mode
        startup._manual_disconnect(); settle()
        first = MachineProfile.new(name='Borne labo', host='192.168.1.40', password='one%')
        second = MachineProfile.new(name='Borne atelier', host='192.168.1.52', password='two%')
        assert workspace._save([first, second])
        assert workspace.close_session(workspace.current_profile.id)
        workspace.open_profile(first)
        workspace.open_profile(second)
        settle()
        assert len(workspace.sessions) == 2, errors
        a, b = [workspace.sessions[p.id]['app'] for p in (first, second)]
        assert a.ssh is not b.ssh and a.ssh_queue is not b.ssh_queue
        assert a.diagnostic_recorder is not b.diagnostic_recorder
        assert a.config is not b.config
        assert a.ssh.host == first.host and b.ssh.host == second.host
        assert a.ssh.password == 'one%' and b.ssh.password == 'two%'
        # Repeated double-clicks select one session and launch one reconnect.
        pane = workspace.sessions[first.id]['pane']
        with patch.object(a, 'force_reconnect') as reconnect:
            workspace.open_profile(first)
            reconnect.assert_not_called()  # initial connection still pending
            pane.connection_pending = False
            workspace.open_profile(first)
            workspace.open_profile(first)
            reconnect.assert_called_once()
        a.connected = a.ssh.connected = b.connected = b.ssh.connected = True
        a.ssh.backend.exec = Mock(return_value=(0, 'idle accepted', ''))
        b.ssh.backend.exec = Mock(return_value=(0, 'idle accepted', ''))
        # Real SSHQueue dispatch and callback, not a mocked queue.
        a.send_idle_command()
        settle(1600)
        assert a.ssh.backend.exec.call_count == 1
        assert '-S -a -s ocpp -m Idle' in a.ssh.backend.exec.call_args.args[0]
        b.ssh.backend.exec.assert_not_called()
        assert not a._idle_pending
        b.send_idle_command()
        settle(1600)
        assert b.ssh.backend.exec.call_count == 1
        workspace.open_profile(second)
        assert len(workspace.sessions) == 2
        b.cosphi_mode_check.invoke(); settle()
        assert b.use_cosphi_var.get()
        assert str(b.active_entry.cget('state')) == 'disabled'
        assert str(b.cosphi_active_entry.cget('state')) == 'normal'
        b.cosphi_mode_check.invoke(); settle()
        assert not b.use_cosphi_var.get()
        assert str(b.active_entry.cget('state')) == 'normal'
        assert b.ssh.backend.exec.call_count == 1
        assert abs(b.active_entry.winfo_rooty() - b.cosphi_active_entry.winfo_rooty()) <= 2
        assert abs(b.btn_send_power.winfo_rooty() - b.btn_send_cosphi.winfo_rooty()) <= 2
        for profile in (first, second):
            workspace.select_profile(profile.id)
            settle()
            assert str(workspace.root.cget('menu')) == str(workspace.sessions[profile.id]['pane'].menu)
            workspace._find(None)
            assert workspace.root.focus_get() == workspace.sessions[profile.id]['app'].find_entry
        a._apply_theme('darkly')
        settle()
        a._apply_theme('flatly')
        settle()
        for app in (a, b):
            assert app.log_text.cget('background') == '#18232f'
            assert app.log_text.cget('foreground') == '#e7edf2'
        assert b.btn_disconnect.winfo_width() < workspace.root.winfo_width() // 4
        # Full-width legacy panels under a single-row selector, with no tabs.
        assert not any(child.winfo_class() in ('TNotebook', 'Treeview') for child in workspace.view.winfo_children())
        assert workspace.bar.winfo_height() <= max(child.winfo_height() for child in workspace.bar.winfo_children()) + 16
        assert workspace.active_session()['pane'].winfo_width() >= workspace.root.winfo_width() - 24
        # The selector is below the original logo/title row, inside its header.
        for profile in (first, second):
            workspace.select_profile(profile.id); settle()
            row = workspace.bar
            header = row.master
            logos_and_title = [child for child in header.winfo_children() if child is not row]
            assert row.winfo_rooty() >= max(child.winfo_rooty() + child.winfo_height() for child in logos_and_title)
            assert row.master is not workspace.root
        # Drive the actual combo event: selecting an unopened profile must hide
        # the previous target's controls, while preserving both SSH connections.
        third = MachineProfile.new(name='Borne essais', host='192.168.1.68')
        assert workspace._save([first, second, third])
        workspace.profile_combo.current(2)
        workspace.profile_combo.event_generate('<<ComboboxSelected>>'); settle()
        assert workspace.selected().id == third.id
        unopened = workspace.active_session()['app']
        assert not unopened.connected and unopened.host == third.host
        assert unopened.file_list.winfo_exists()
        assert str(workspace.root.cget('menu')) == str(unopened.root.menu)
        assert unopened.simulator_menu.entrycget(0, 'state') != 'disabled'
        assert not a.root.winfo_ismapped() and not b.root.winfo_ismapped()
        assert a.ssh.connected and b.ssh.connected
        workspace.profile_combo.current(1)
        workspace.profile_combo.event_generate('<<ComboboxSelected>>'); settle()
        assert workspace.active_session()['app'] is b
        assert b.root.winfo_ismapped() and not a.root.winfo_ismapped()
        # Existing secondary tools still open with this per-session owner.
        b.open_energy_manager(); settle()
        assert b._energy_win and b._energy_win.win.winfo_exists()
        b._energy_win.close()
        b.open_gridcodes_migration(); settle()
        assert b._migration_window and b._migration_window.window.winfo_exists()
        b._migration_window.close()
        with patch.object(b, '_load_test_sequence_steps', return_value=[]), patch.object(b, '_save_test_sequence_steps'):
            b.open_test_sequence(); settle()
        assert b._sequence_win and b._sequence_win.win.winfo_exists()
        assert b._sequence_win.progress_bar.winfo_ismapped()
        assert b._sequence_win.sequence_log_frame.winfo_ismapped()
        b._sequence_win.close(force=True); settle()
        # Windows are owned by separate frames and target labels are explicit.
        first_window = tk.Toplevel(a.root); first_window.title('Edit first')
        second_window = tk.Toplevel(b.root); second_window.title('Edit second')
        settle()
        assert first.host in first_window.title()
        assert second.host in second_window.title()
        a.ssh_queue.busy = True
        with patch('src.machines_ui.messagebox.showinfo'):
            assert not workspace.close_session(first.id)
        a.ssh_queue.busy = False
        assert workspace.close_session(first.id)
        settle()
        assert second_window.winfo_exists()
        assert b.ssh.connected and b.ssh_queue.running
        # Edit a closed profile through its actual form; preserve its password.
        workspace._edit(first); settle()
        dialog = [child for child in workspace.root.winfo_children() if isinstance(child, tk.Toplevel)][-1]
        audit_profile_dialog(dialog)
        form = dialog._rbm_profile_form
        entries = [child for child in form.winfo_children() if child.winfo_class() == 'TEntry']
        assert entries[-1].get() == 'one%'
        entries[1].delete(0, 'end'); entries[1].insert(0, '192.168.1.99')
        actions = dialog._rbm_profile_actions
        [button for button in actions.winfo_children() if str(button.cget('text')) == 'Save'][0].invoke()
        settle()
        edited = next(p for p in workspace.store.load() if p.id == first.id)
        assert edited.host == '192.168.1.99' and edited.password == 'one%'
        assert b.ssh.host == second.host
        # Keep original P/Q/CosPhi/Idle controls and full width when resizing.
        workspace.select_profile(second.id); settle()
        workspace.add_profile(); settle()
        dialog = [child for child in workspace.root.winfo_children() if isinstance(child, tk.Toplevel)][-1]
        audit_profile_dialog(dialog)
        form = dialog._rbm_profile_form
        entries = [child for child in form.winfo_children() if child.winfo_class() == 'TEntry']
        entries[0].insert(0, 'Borne ajoutée')
        entries[1].insert(0, '192.168.1.77')
        entries[-1].insert(0, 'new%password')
        [button for button in dialog._rbm_profile_actions.winfo_children() if str(button.cget('text')) == 'Save'][0].invoke(); settle()
        added = workspace.selected()
        assert added.name == 'Borne ajoutée' and added.password == 'new%password'
        assert not workspace.active_session()['app'].connected
        with patch('src.machines_ui.messagebox.askyesno', return_value=True):
            workspace.bar.delete_button.invoke(); settle()
        assert added.id not in [p.id for p in workspace.store.load()]
        # Close must discard a valid unsaved form, never save it implicitly.
        previous_bytes = workspace.store.path.read_bytes()
        workspace.add_profile(); settle()
        dialog = [child for child in workspace.root.winfo_children() if isinstance(child, tk.Toplevel)][-1]
        entries = [child for child in dialog._rbm_profile_form.winfo_children() if child.winfo_class() == 'TEntry']
        entries[0].insert(0, 'Ne pas enregistrer')
        entries[1].insert(0, '192.168.1.88')
        [button for button in dialog._rbm_profile_actions.winfo_children() if str(button.cget('text')) == 'Close'][0].invoke(); settle()
        assert not dialog.winfo_exists()
        assert workspace.store.path.read_bytes() == previous_bytes
        workspace.select_profile(second.id); settle()
        for width, height in ((1920, 1040), (1366, 720), (1024, 650)):
            workspace.root.geometry(f'{width}x{height}')
            settle()
            assert b.btn_send_power.winfo_exists() and b.btn_send_cosphi.winfo_exists()
            assert b.btn_idle.winfo_exists()
            # The entire log footer stays inside the window at every size,
            # regardless of the upper controls' minimum requested height.
            for log_widget in (b._main_log_frame, b.log_text):
                assert log_widget.winfo_ismapped()
                assert log_widget.winfo_rooty() >= workspace.root.winfo_rooty()
                assert log_widget.winfo_rooty() + log_widget.winfo_height() <= workspace.root.winfo_rooty() + workspace.root.winfo_height()
            assert b.log_text.winfo_height() >= b.log_text.winfo_reqheight()
            assert int(b.log_text.cget('height')) >= 5
            # Compact displays must still expose the bottom controls by scrolling.
            b._main_scroll.canvas.yview_moveto(1); settle()
            for control in (b.btn_monitor, b.btn_restart_services, b.btn_reboot):
                assert control.winfo_rooty() + control.winfo_height() <= b._main_scroll.canvas.winfo_rooty() + b._main_scroll.canvas.winfo_height()
            b._main_scroll.canvas.yview_moveto(0); settle()
            assert b._main_scroll.canvas.winfo_rooty() + b._main_scroll.canvas.winfo_height() <= b._main_log_frame.winfo_rooty()
            if width == 1920 and scale <= 2:
                for control in (b.btn_monitor, b.btn_restart_services, b.btn_reboot, b.btn_send_power, b.btn_send_cosphi, b.btn_idle):
                    assert control.winfo_rooty() + control.winfo_height() <= b._main_scroll.canvas.winfo_rooty() + b._main_scroll.canvas.winfo_height(), str(control)
            assert b.root.winfo_width() >= workspace.root.winfo_width() - 24
            assert workspace.bar.winfo_height() <= max(child.winfo_height() for child in workspace.bar.winfo_children()) + 16
            assert int(workspace.bar.cget('highlightthickness')) == 1
            assert workspace.bar.cget('highlightbackground') != workspace.bar.cget('background')
            assert workspace.bar.winfo_width() >= workspace.root.winfo_width() - 70
            for control in (workspace.profile_combo, workspace.connect_button, workspace.edit_button, workspace.bar.add_button, workspace.bar.delete_button):
                assert control.winfo_rootx() >= workspace.root.winfo_rootx()
                assert control.winfo_rootx() + control.winfo_width() <= workspace.root.winfo_rootx() + workspace.root.winfo_width()
        # Deleting every saved profile must retain the full UI and Tools menu.
        for profile in list(workspace.profiles):
            workspace.select_profile(profile.id); settle()
            app = workspace.active_session()['app']
            app._manual_disconnect(); settle()
            with patch('src.machines_ui.messagebox.askyesno', return_value=True):
                workspace.bar.delete_button.invoke(); settle()
        assert workspace.store.load() == []
        empty = workspace.active_session()['app']
        assert empty.file_list.winfo_exists()
        assert empty.simulator_menu.entrycget(0, 'state') != 'disabled'
        assert str(workspace.root.cget('menu')) == str(empty.root.menu)
        workspace.close()
        workspace.root.after(250, workspace.root.quit)
        workspace.root.mainloop()
        assert not errors, errors
        print('Two sessions, independent Idle dispatch, menu/Find routing, dialogs, close guards, compact selector, simulator menu and resize: OK')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--scale', type=float, default=1.3333)
    args = parser.parse_args()
    run(args.scale)
