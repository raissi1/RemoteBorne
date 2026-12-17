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
    with tempfile.TemporaryDirectory() as directory, patch('src.RemoteBorneManager.SSHManager.start'), patch('src.machines_ui.messagebox.showerror', side_effect=lambda *a, **k: errors.append(a)):
        workspace = MachinesWorkspace(cfg, Path(directory) / 'machines.ini', RemoteBorneApp)
        workspace.root.tk.call('tk', 'scaling', scale)
        workspace.root.report_callback_exception = lambda *args: errors.append(args)
        def settle(ms=100):
            workspace.root.after(ms, workspace.root.quit)
            workspace.root.mainloop()
        first = MachineProfile.new(name='Borne labo', host='192.168.1.40', password='one%')
        second = MachineProfile.new(name='Borne atelier', host='192.168.1.52', password='two%')
        assert workspace._save([first, second])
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
        # Full-width legacy panels under a single-row selector, with no tabs.
        assert not any(child.winfo_class() in ('TNotebook', 'Treeview') for child in workspace.view.winfo_children())
        assert workspace.bar.winfo_height() <= max(child.winfo_height() for child in workspace.bar.winfo_children()) + 8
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
        assert workspace.active_session() is None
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
        form = dialog.winfo_children()[0]
        entries = [child for child in form.winfo_children() if child.winfo_class() == 'TEntry']
        assert entries[-1].get() == 'one%'
        entries[1].delete(0, 'end'); entries[1].insert(0, '192.168.1.99')
        actions = form.winfo_children()[-1]
        [button for button in actions.winfo_children() if str(button.cget('text')) == 'Enregistrer'][0].invoke()
        settle()
        edited = next(p for p in workspace.store.load() if p.id == first.id)
        assert edited.host == '192.168.1.99' and edited.password == 'one%'
        assert b.ssh.host == second.host
        # Keep original P/Q/CosPhi/Idle controls and full width when resizing.
        workspace.select_profile(second.id); settle()
        workspace.add_profile(); settle()
        for child in workspace.root.winfo_children():
            if isinstance(child, tk.Toplevel):
                child.destroy()
        for width, height in ((1450, 900), (1024, 650)):
            workspace.root.geometry(f'{width}x{height}')
            settle()
            assert b.btn_send_power.winfo_exists() and b.btn_send_cosphi.winfo_exists()
            assert b.btn_idle.winfo_exists()
            assert b.root.winfo_width() >= workspace.root.winfo_width() - 24
            assert workspace.bar.winfo_height() <= max(child.winfo_height() for child in workspace.bar.winfo_children()) + 8
            for control in (workspace.profile_combo, workspace.connect_button, workspace.edit_button):
                assert control.winfo_rootx() >= workspace.root.winfo_rootx()
                assert control.winfo_rootx() + control.winfo_width() <= workspace.root.winfo_rootx() + workspace.root.winfo_width()
        workspace.close()
        workspace.root.after(250, workspace.root.quit)
        workspace.root.mainloop()
        assert not errors, errors
        print('Two sessions, independent Idle dispatch, menu/Find routing, dialogs, close guards, compact selector and resize: OK')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--scale', type=float, default=1.3333)
    args = parser.parse_args()
    run(args.scale)
