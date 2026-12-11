"""Monitoring failures must not manufacture a global SSH disconnection."""
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from src.RemoteBorneManager import RemoteBorneApp
from src.ssh_manager import SSHManager


class TestMonitorConnection(unittest.TestCase):
    def manager(self):
        manager = SSHManager('test', 'root', 'test', timeout=30)
        manager.connected = True
        manager.backend = Mock()
        manager.set_ui_callback(Mock())
        return manager

    def test_command_deadline_does_not_disconnect_sync_or_async(self):
        for asynchronous in (False, True):
            with self.subTest(asynchronous=asynchronous):
                manager = self.manager()
                manager.backend.exec.side_effect = [(1, '', 'Timeout after 5 seconds'), (0, 'alive', '')]
                if asynchronous:
                    done = threading.Event()
                    results = []
                    def callback(result):
                        results.append(result)
                        done.set()
                    manager.execute('read log', callback=callback, auto_retry=False)
                    self.assertTrue(done.wait(2))
                    result = results[0]
                else:
                    result = manager.execute_sync('read log', auto_retry=False)
                self.assertFalse(result['success'])
                self.assertTrue(manager.connected)
                self.assertTrue(manager.execute_sync('echo alive', auto_retry=False)['success'])
                manager._ui_callback.assert_not_called()

    def test_real_transport_failure_still_disconnects_once(self):
        manager = self.manager()
        manager.backend.exec.return_value = (1, '', 'Network error: Connection timed out')
        self.assertFalse(manager.execute_sync('read log', auto_retry=False)['success'])
        self.assertFalse(manager.connected)
        manager._mark_transport_failure('Connection reset')
        manager._ui_callback.assert_called_once_with('disconnected', None)

    def test_heartbeat_honors_connection_timeout(self):
        app = RemoteBorneApp.__new__(RemoteBorneApp)
        app.ssh = self.manager()
        app.ssh_queue = Mock(busy=False, pause_monitoring=False)
        app.ssh_queue.q.empty.return_value = True
        app.ssh_queue.lock = threading.Lock()
        app._manual_disconnect_mode = False
        app._alive_stop = False
        app.alive_interval = 10
        app.ssh_timeout = 30
        app.log = Mock()
        def probe(command, **kwargs):
            app._alive_stop = True
            return {'success': True}
        app.ssh.execute_sync = Mock(side_effect=probe)
        with patch('src.RemoteBorneManager.threading.Thread') as thread:
            app._start_alive_monitor()
            thread.call_args.kwargs['target']()
        app.ssh.execute_sync.assert_called_once_with(
            'echo alive', timeout=30, auto_retry=False, log_errors=False)

    def test_missing_log_does_not_disconnect(self):
        manager = self.manager()
        manager.backend.exec.return_value = (1, '', 'tail: EnergyManager.log: No such file or directory')
        self.assertFalse(manager.execute_sync('tail log', auto_retry=False)['success'])
        self.assertTrue(manager.connected)
        manager._ui_callback.assert_not_called()

    def test_monitor_uses_configured_timeout_and_recent_log_lines(self):
        app = RemoteBorneApp.__new__(RemoteBorneApp)
        app.ssh_queue = Mock(pause_monitoring=False)
        app.ssh_timeout = 30
        app.update_temp_and_soc()
        command = app.ssh_queue.execute.call_args.args[0]
        options = app.ssh_queue.execute.call_args.kwargs
        self.assertEqual(options['timeout'], 30)
        self.assertFalse(options['auto_retry'])
        for filename in ('derate.log', 'ChargerApp.log'):
            self.assertIn('tail -n 600 /var/aux/ChargerApp/' + filename, command)
        # Execute the generated read against real files, including a large old
        # prefix. Only recent values are returned; absent files remain optional.
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / 'derate.log').write_text('DerateDetails: PowerBoard Relay T1: 99\n' + 'old\n' * 1000 + 'DerateDetails: PowerBoard Relay T1: 35\n')
            (base / 'ChargerApp.log').write_text('evPresentSoC: 10\n' + 'old\n' * 1000 + 'evPresentSoC: 85\n')
            local_command = command.replace('/var/aux/ChargerApp/', base.as_posix() + '/')
            # POSIX shell integration; Windows runs all command/state checks above.
            import os
            if os.name == 'nt':
                return
            result = subprocess.run(local_command, shell=True, capture_output=True, text=True, timeout=3)
            self.assertEqual(result.returncode, 0)
            self.assertIn('T1: 35', result.stdout)
            self.assertIn('85', result.stdout)
            self.assertNotIn('99', result.stdout)
            (base / 'derate.log').unlink()
            (base / 'ChargerApp.log').unlink()
            result = subprocess.run(local_command, shell=True, capture_output=True, text=True, timeout=3)
            self.assertEqual(result.returncode, 0)
            self.assertIn('===SOC===', result.stdout)


if __name__ == '__main__':
    unittest.main()
