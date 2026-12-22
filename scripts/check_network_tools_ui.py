#!/usr/bin/env python3
"""Offline GUI checks: discovery selection, cancellation, credentials and review."""
import argparse
import configparser
from pathlib import Path
import sys
import tempfile
import threading
import tkinter as tk
from unittest.mock import patch, Mock
import ttkbootstrap as ttk
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.machines_ui import MachinesWorkspace
from src.RemoteBorneManager import RemoteBorneApp
from src.network_discovery import Device
from src.network_tools_ui import open_discovery, open_diagnostic
from src.file_review import open_review


def descendants(window):
    for child in window.winfo_children():
        yield child
        yield from descendants(child)


def button(window, caption):
    return next(child for child in descendants(window) if child.winfo_class() == 'TButton' and child.cget('text') == caption)


parser = argparse.ArgumentParser()
parser.add_argument('--scale', type=float, default=1.3333)
args = parser.parse_args()

cfg = configparser.ConfigParser(interpolation=None)
cfg.read(ROOT / 'config/config.example.ini'); cfg['SSH']['host'] = ''
errors = []
with tempfile.TemporaryDirectory() as directory, patch('src.RemoteBorneManager.SSHManager.start'), patch('src.RemoteBorneManager.SSHManager.force_reconnect'), patch('src.utils_ui.screen_work_area', return_value=(0, 0, 1024, 700)):
    window = ttk.Window(themename='flatly')
    window.tk.call('tk', 'scaling', args.scale)
    with patch('src.machines_ui.ttk.Window', return_value=window):
        workspace = MachinesWorkspace(cfg, Path(directory) / 'machines.ini', RemoteBorneApp)
    root = workspace.root
    root.report_callback_exception = lambda *args: errors.append(args)
    def settle(delay=150):
        root.after(delay, root.quit); root.mainloop()
    def assert_visible(control, dialog):
        assert control.winfo_ismapped(), str(control)
        left, top = control.winfo_rootx(), control.winfo_rooty()
        right, bottom = left + control.winfo_width(), top + control.winfo_height()
        ancestor = control.master
        while ancestor is not None:
            assert left >= ancestor.winfo_rootx() and top >= ancestor.winfo_rooty(), str(control)
            assert right <= ancestor.winfo_rootx() + ancestor.winfo_width() + 1, str(control)
            assert bottom <= ancestor.winfo_rooty() + ancestor.winfo_height() + 1, str(control)
            if ancestor is dialog:
                break
            ancestor = ancestor.master
    def audit_actions(dialog, captions):
        original = dialog.geometry()
        for geometry in (original, f'{dialog.winfo_width()}x300'):
            dialog.geometry(geometry); settle()
            for caption in captions:
                assert_visible(button(dialog, caption), dialog)
        dialog.geometry(original); settle()

    for theme in ('flatly', 'darkly'):
        workspace.active_session()['app']._apply_theme(theme)
        workspace.add_profile(); settle()
        editor = next(child for child in root.winfo_children() if isinstance(child, tk.Toplevel))
        entries = [child for child in editor._rbm_profile_form.winfo_children() if child.winfo_class() == 'TEntry']
        entries[0].insert(0, 'Atelier'); entries[4].insert(0, 'secret%password')
        with patch('src.network_tools_ui.discover_devices', return_value=[Device('PBX-0007291', '192.168.1.70', '_sftp-ssh._tcp.local.', 22), Device('Printer', '192.168.1.10', '_http._tcp.local.', 80)]):
            button(editor, 'Discover devices…').invoke(); settle(350)
            discovery = next(child for child in editor.winfo_children() if isinstance(child, tk.Toplevel))
            tree = next(child for child in descendants(discovery) if child.winfo_class() == 'Treeview')
            audit_actions(discovery, ('Refresh', 'Use this IP', 'Close'))
            filters = next(child for child in descendants(discovery) if child.winfo_class() == 'TCombobox')
            assert len(tree.get_children()) == 1
            filters.current(1); filters.event_generate('<<ComboboxSelected>>'); settle()
            assert len(tree.get_children()) == 2
            filters.current(0); filters.event_generate('<<ComboboxSelected>>'); settle()
            assert len(tree.get_children()) == 1
            tree.selection_set(tree.get_children()[0]); settle()
            button(discovery, 'Use this IP').invoke(); settle()
        assert entries[1].get() == '192.168.1.70'
        assert entries[2].get() == '22' and entries[3].get() == 'root'
        assert entries[4].get() == 'secret%password'
        assert not workspace.store.path.exists(), 'Discovery persisted a profile without Save'
        assert root.grab_current() is editor
        button(editor, 'Close').invoke(); settle()
        login = Mock(return_value=(0, 'connected', ''))
        def fake_check(host, port, cancel, selected_login):
            assert (host, port) == ('192.168.1.70', 22)
            if selected_login:
                selected_login()
            return ['TCP reachable.', 'Login tested.' if selected_login else 'Login not requested.']
        with patch('src.network_tools_ui.check_connection', side_effect=fake_check):
            diagnostic = open_diagnostic(root, '192.168.1.70', 22, login)
            audit_actions(diagnostic.win, ('Run diagnostic', 'Close'))
            button(diagnostic.win, 'Run diagnostic').invoke(); settle(350)
            login.assert_not_called()
            check = next(child for child in descendants(diagnostic.win) if child.winfo_class() == 'TCheckbutton')
            check.invoke(); button(diagnostic.win, 'Run diagnostic').invoke(); settle(350)
            login.assert_called_once()
            text = next(child for child in descendants(diagnostic.win) if child.winfo_class() == 'Text')
            assert 'Login tested.' in text.get('1.0', 'end')
            audit_actions(diagnostic.win, ('Run diagnostic', 'Close'))
            with patch('src.network_tools_ui.check_connection', side_effect=OSError('test')):
                button(diagnostic.win, 'Run diagnostic').invoke(); settle(350)
                assert 'Operation failed.' in text.get('1.0', 'end')
                audit_actions(diagnostic.win, ('Run diagnostic', 'Close'))
            diagnostic.close(); settle()
        cancelled = threading.Event()
        def wait_cancel(event):
            event.wait(2); cancelled.set(); return []
        with patch('src.network_tools_ui.discover_devices', side_effect=wait_cancel):
            discovery = open_discovery(root, lambda ip: None)
            discovery.close(); settle(350)
            assert cancelled.is_set()
        upload = Mock()
        review = open_review(root, '/grid/test.properties', 'énergie=1\n', 'énergie=2\n', upload)
        settle()
        for control in (button(review, 'Close'), button(review, 'Upload')):
            assert control.winfo_ismapped()
            assert control.winfo_rooty() + control.winfo_height() <= review.winfo_rooty() + review.winfo_height()
        text = next(child for child in descendants(review) if child.winfo_class() == 'Text')
        assert '-énergie=1' in text.get('1.0', 'end') and '+énergie=2' in text.get('1.0', 'end')
        button(review, 'Close').invoke(); upload.assert_not_called()
        review = open_review(root, '/grid/test.properties', 'a', 'b', upload); settle()
        option = next(child for child in descendants(review) if child.winfo_class() == 'TCheckbutton')
        audit_actions(review, ('Upload', 'Close'))
        assert_visible(option, review)
        option.invoke(); button(review, 'Upload').invoke(); upload.assert_called_once_with(False)
    assert not errors, errors
    workspace.close(); settle(300)
print('Bonjour selection/cancel, credential preservation, diagnostic opt-in, review/footer and themes: OK')
