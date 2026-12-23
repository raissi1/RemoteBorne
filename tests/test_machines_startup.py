"""Startup contract: the full workbench exists before connecting to a charger."""
import configparser
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from src.machine_profiles import MachineProfile
from src.machines_ui import MachinesWorkspace


class TestMachinesStartup(unittest.TestCase):
    def workspace(self, profiles):
        workspace = MachinesWorkspace.__new__(MachinesWorkspace)
        workspace.config = configparser.ConfigParser(interpolation=None)
        workspace.config.read_dict({'SSH': {'host': '', 'username': 'root', 'password': ''}, 'PATHS': {}})
        workspace.root = Mock()
        workspace.view = Mock()
        workspace.selector_rows = []
        workspace.sessions = {}
        workspace.profiles = profiles
        workspace.current_profile = MachineProfile(id='current_test', name='Session courante', host='')
        workspace._selected_profile_id = None
        workspace._profile_ids = []
        workspace._building_session = False
        workspace.store = Mock()
        workspace._profile_error = None
        def create_app(config, root, auto_connect):
            return SimpleNamespace(host=config['SSH']['host'], port=int(config['SSH']['port']),
                connected=False, _simulation_mode=False, force_reconnect=Mock(),
                ssh=SimpleNamespace(_reconnect_in_progress=False))
        workspace.app_factory = Mock(side_effect=create_app)
        return workspace

    def test_selecting_saved_profile_builds_workbench_and_menu_without_connecting(self):
        profile = MachineProfile.new(name='Borne', host='192.168.1.40')
        workspace = self.workspace([profile])
        pane = Mock(menu='legacy_native_menu', connection_pending=False)
        with patch('src.machines_ui.ttk.Frame'), patch('src.machines_ui.SessionPane', return_value=pane):
            workspace.refresh_profiles()
        self.assertIsNotNone(workspace.active_session())
        self.assertEqual(workspace.active_session()['app'].host, profile.host)
        self.assertFalse(workspace.app_factory.call_args.kwargs['auto_connect'])
        workspace.root.configure.assert_called_with(menu='legacy_native_menu')
        workspace.active_session()['app'].force_reconnect.assert_not_called()
        workspace.connect_selected()
        workspace.connect_selected()
        workspace.active_session()['app'].force_reconnect.assert_called_once()

    def test_empty_profile_file_still_builds_workbench_and_does_not_save_virtual_profile(self):
        workspace = self.workspace([])
        pane = Mock(menu='legacy_native_menu', connection_pending=False)
        with patch('src.machines_ui.ttk.Frame'), patch('src.machines_ui.SessionPane', return_value=pane):
            workspace.refresh_profiles()
        self.assertIsNotNone(workspace.active_session())
        workspace.root.configure.assert_called_with(menu='legacy_native_menu')
        self.assertEqual(workspace.profiles, [])
        workspace.store.save.assert_not_called()
        self.assertFalse(workspace.app_factory.call_args.kwargs['auto_connect'])
