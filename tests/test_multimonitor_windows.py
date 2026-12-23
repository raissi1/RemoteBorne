"""Secondary dialogs follow their parent monitor, including negative origins."""
import ctypes
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from src.utils_ui import center_window, screen_work_area


class TestMonitorPositioning(unittest.TestCase):
    def test_windows_uses_parent_rectangle_and_monitor_work_area(self):
        window = Mock()
        window.winfo_rootx.return_value = -1500
        window.winfo_rooty.return_value = 120
        window.winfo_width.return_value = 900
        window.winfo_height.return_value = 650
        def monitor(rect, flags):
            self.assertEqual((rect._obj.left, rect._obj.top), (-1500, 120))
            self.assertEqual(flags, 2)
            return 0x123456789
        def info(handle, pointer):
            self.assertEqual(handle, 0x123456789)
            pointer._obj.rcWork.left = -1920
            pointer._obj.rcWork.top = 0
            pointer._obj.rcWork.right = 0
            pointer._obj.rcWork.bottom = 1040
            return True
        user32 = SimpleNamespace(MonitorFromRect=Mock(side_effect=monitor),
                                 GetMonitorInfoW=Mock(side_effect=info))
        with patch('src.utils_ui.sys.platform', 'win32'), patch.object(ctypes, 'windll', SimpleNamespace(user32=user32), create=True):
            self.assertEqual(screen_work_area(window), (-1920, 0, 0, 1040))

    def test_centering_uses_parent_monitor_without_clamping_to_primary(self):
        for area, origin in [((1920, 0, 3840, 1040), (2100, 100)),
                             ((-1920, 0, 0, 1040), (-1800, 100)),
                             ((0, -1080, 1920, -40), (100, -1000))]:
            with self.subTest(area=area):
                parent, dialog = Mock(), Mock()
                parent.winfo_exists.return_value = True
                parent.winfo_rootx.return_value, parent.winfo_rooty.return_value = origin
                parent.winfo_width.return_value = 1000
                parent.winfo_height.return_value = 700
                dialog._rbm_surface_themed = True
                dialog.geometry.return_value = '600x400+0+0'
                dialog.winfo_rooty.return_value = 0
                dialog.minsize.return_value = (200, 150)
                with patch('src.utils_ui.apply_window_icon'), patch('src.utils_ui.screen_work_area', return_value=area) as work_area:
                    center_window(parent, dialog, 600, 400)
                work_area.assert_called_once_with(parent)
                dialog.geometry.assert_called_with(f'600x400+{origin[0] + 200}+{origin[1] + 150}')
