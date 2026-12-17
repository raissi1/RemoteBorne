import unittest
from unittest.mock import Mock
from src.RemoteBorneManager import RemoteBorneApp


class TestIdleCommand(unittest.TestCase):
    def app(self):
        app = RemoteBorneApp.__new__(RemoteBorneApp)
        app.connected = True
        app._closing = False
        app.host, app.port = '10.0.0.1', 22
        app.ssh_timeout = 30
        app._sequence_operation_blocked = Mock(return_value=False)
        app._safe_mark_user_command = Mock()
        app._popup_warning = Mock()
        app._update_controls_state = Mock()
        app.log = Mock()
        app.btn_idle = Mock()
        app.ssh_queue = Mock()
        app.ssh_queue.execute.return_value = True
        return app

    def test_idle_uses_exact_mode_flags_on_own_queue_without_retry(self):
        first, second = self.app(), self.app()
        first.send_idle_command()
        command = first.ssh_queue.execute.call_args.args[0]
        self.assertTrue(command.endswith('LD_LIBRARY_PATH=/usr/local/lib "$EM_TOOL" -S -a -s ocpp -m Idle'))
        options = first.ssh_queue.execute.call_args.kwargs
        self.assertFalse(options['auto_retry'])
        first.send_idle_command()
        first.ssh_queue.execute.assert_called_once()
        second.ssh_queue.execute.assert_not_called()
        options['callback']({'success': False, 'err':'timeout'})
        self.assertFalse(first._idle_pending)
        first._update_controls_state.assert_called_once()

    def test_idle_blocked_during_sequence_and_when_disconnected(self):
        app = self.app()
        app._sequence_operation_blocked.return_value = True
        app.send_idle_command()
        app.ssh_queue.execute.assert_not_called()
        app._sequence_operation_blocked.return_value = False
        app.connected = False
        app.send_idle_command()
        app.ssh_queue.execute.assert_not_called()

    def test_queue_rejection_reenables_idle(self):
        app = self.app()
        app.ssh_queue.execute.return_value = False
        app.send_idle_command()
        self.assertFalse(app._idle_pending)
        app._update_controls_state.assert_called_once()
