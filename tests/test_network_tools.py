import socket
import subprocess
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from src.network_discovery import check_connection, discover_devices, charging_stations, Device
from src.file_review import backup_command, unified_changes


class TestConnectionDiagnostic(unittest.TestCase):
    def test_refused_and_dns_errors_do_not_try_credentials(self):
        login = Mock()
        for error, expected in [(ConnectionRefusedError(), 'refused'), (socket.gaierror(), 'DNS'), (TimeoutError(), 'Timeout')]:
            with self.subTest(error=type(error)), patch('src.network_discovery.socket.create_connection', side_effect=error):
                self.assertIn(expected, ' '.join(check_connection('device', 22, threading.Event(), login)))
        login.assert_not_called()

    def test_login_classification_does_not_expose_raw_output(self):
        connection = Mock()
        connection.__enter__ = Mock(return_value=connection)
        connection.__exit__ = Mock(return_value=False)
        connection.recv.return_value = b'SSH-2.0-server\r\n'
        for result, expected in [((0, 'connected', ''), 'accepted'), ((1, '', 'Access denied SECRET'), 'rejected'), ((1, '', 'Host key unknown SECRET'), 'verification')]:
            with patch('src.network_discovery.socket.create_connection', return_value=connection):
                output = ' '.join(check_connection('host', 22, threading.Event(), lambda: result))
                self.assertIn(expected, output)
                self.assertNotIn('SECRET', output)

    def test_fragmented_ssh_greeting_is_recognized(self):
        connection = Mock()
        connection.__enter__ = Mock(return_value=connection)
        connection.__exit__ = Mock(return_value=False)
        connection.recv.side_effect = [b'SS', b'H-2.0-server\r\n']
        with patch('src.network_discovery.socket.create_connection', return_value=connection):
            self.assertIn('greeting received', ' '.join(check_connection('host', 22, threading.Event())))

    def test_cancel_before_connect_does_not_open_socket(self):
        cancel = threading.Event(); cancel.set()
        with patch('src.network_discovery.socket.create_connection') as connect:
            self.assertEqual(check_connection('host', 22, cancel), [])
            connect.assert_not_called()


class TestBonjour(unittest.TestCase):
    def test_collects_names_and_addresses_and_closes_resources(self):
        zc = Mock()
        info = SimpleNamespace(port=22, server='borne.local.', parsed_addresses=lambda version: ['192.168.1.30'])
        zc.get_service_info.return_value = info
        browser = Mock()
        def browse(client, services, listener):
            self.assertIn('_ssh._tcp.local.', services)
            self.assertIn('_sftp-ssh._tcp.local.', services)
            self.assertIn('_charging-station._tcp.local.', services)
            listener.add_service(client, '_ssh._tcp.local.', 'Atelier._ssh._tcp.local.')
            return browser
        module = SimpleNamespace(Zeroconf=Mock(return_value=zc),
            ZeroconfServiceTypes=SimpleNamespace(find=Mock(return_value=['_ssh._tcp.local.'])),
            ServiceBrowser=Mock(side_effect=browse), IPVersion=SimpleNamespace(V4Only=4))
        with patch.dict('sys.modules', zeroconf=module):
            rows = discover_devices(threading.Event(), duration=0)
        self.assertEqual((rows[0].name, rows[0].address, rows[0].port), ('Atelier', '192.168.1.30', 22))
        zc.close.assert_called_once(); browser.cancel.assert_called_once()

    def test_station_filter_groups_pbxs_and_explicit_service_without_hiding_all_mode(self):
        rows = [Device('PBX-0007291', '192.168.1.134', '_sftp-ssh._tcp.local.', 22),
                Device('PBX-0007291', '192.168.1.134', '_ssh._tcp.local.', 22),
                Device('Other charger', '192.168.1.135', '_charging-station._tcp.local.', 1234),
                Device('Printer', '192.168.1.10', '_http._tcp.local.', 80)]
        stations = charging_stations(rows)
        self.assertEqual({row.address for row in stations}, {'192.168.1.134', '192.168.1.135'})
        self.assertEqual(next(row.service for row in stations if row.address == '192.168.1.134'), '_ssh._tcp.local.')
        self.assertEqual(len(rows), 4)

    def test_cancel_still_closes_zeroconf(self):
        zc = Mock()
        import zeroconf
        event = threading.Event(); event.set()
        with patch.object(zeroconf, 'Zeroconf', return_value=zc), patch.object(zeroconf.ZeroconfServiceTypes, 'find', return_value=[]), patch.object(zeroconf, 'ServiceBrowser') as browser:
            self.assertEqual(discover_devices(event), [])
            browser.assert_not_called()
        zc.close.assert_called_once()


class TestFileReview(unittest.TestCase):
    def test_diff_preserves_unicode_and_marks_removed_added_lines(self):
        diff = unified_changes('énergie=1\n', 'énergie=2\n', '/grid/test.properties')
        self.assertIn('-énergie=1', diff); self.assertIn('+énergie=2', diff)

    def test_preview_is_explicit_about_truncation_and_missing_newlines(self):
        self.assertIn('No newline at end of file', unified_changes('one', 'two', '/test'))
        self.assertIn('PREVIEW LIMITED', unified_changes('', 'a\n' * 6000, '/test'))

    @unittest.skipIf(__import__('os').name == 'nt', 'POSIX remote shell integration')
    def test_backup_copies_exact_bytes_and_quotes_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            original = Path(directory) / "file ' quoted $(echo injected).properties"
            data = 'énergie=1\r\n'.encode('utf-8'); original.write_bytes(data)
            command, backup = backup_command(str(original))
            subprocess.run(['sh', '-c', command], check=True)
            self.assertEqual(Path(backup).read_bytes(), data)
            self.assertEqual(original.read_bytes(), data)
            command2, backup2 = backup_command(str(original))
            self.assertNotEqual(backup, backup2)

    @unittest.skipIf(__import__('os').name == 'nt', 'POSIX remote shell integration')
    def test_backup_refuses_a_directory_or_broken_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            command, backup = backup_command(directory)
            self.assertNotEqual(subprocess.run(['sh', '-c', command], capture_output=True).returncode, 0)
            link = Path(directory) / 'broken'; link.symlink_to(Path(directory) / 'missing')
            command, _ = backup_command(str(link))
            self.assertNotEqual(subprocess.run(['sh', '-c', command], capture_output=True).returncode, 0)
