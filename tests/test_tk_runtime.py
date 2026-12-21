import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from src.tk_runtime import validate_bundle_files, check_runtime, write_check_report, build_paths


class TestTkPortableRuntime(unittest.TestCase):
    def resources(self, root):
        for name in ('_tcl_data/init.tcl', '_tk_data/tk.tcl', '_tk_data/ttk/ttk.tcl'):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('# test resource\n')
        return dict(tcl_dir=str(root / '_tcl_data'), tk_dir=str(root / '_tk_data'),
                    tcl_version='8.6.13', tk_version='8.6.13')

    def test_missing_tk_script_is_reported_before_initializing_tk(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.resources(root)
            (root / '_tk_data/tk.tcl').unlink()
            with self.assertRaisesRegex(RuntimeError, '_tk_data/tk.tcl'):
                validate_bundle_files(root)
            report = root / 'report.json'
            with patch.object(sys, 'frozen', True, create=True), patch.object(sys, '_MEIPASS', str(root), create=True), patch('src.tk_runtime.inspect_tk') as inspect:
                self.assertEqual(write_check_report(report), 1)
                inspect.assert_not_called()
            result = json.loads(report.read_text())
            self.assertFalse(result['success'])
            self.assertIn('tk.tcl', result['error'])

    def test_frozen_probe_checks_bundled_libraries_and_rejects_host_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            info = self.resources(root)
            with patch.object(sys, 'frozen', True, create=True), patch.object(sys, '_MEIPASS', str(root), create=True), patch('src.tk_runtime.inspect_tk', return_value=info):
                self.assertEqual(check_runtime(), info)
                info = dict(info, tk_dir=str(root.parent / 'host-python/tk8.6'))
                with patch('src.tk_runtime.inspect_tk', return_value=info):
                    with self.assertRaisesRegex(RuntimeError, 'outside the portable'):
                        check_runtime()

    def test_build_paths_requires_both_libraries(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            info = self.resources(root)
            with patch('src.tk_runtime.inspect_tk', return_value=info):
                self.assertEqual(build_paths(), info)
                (root / '_tk_data/tk.tcl').unlink()
                with self.assertRaisesRegex(RuntimeError, 'tk.tcl'):
                    build_paths()
