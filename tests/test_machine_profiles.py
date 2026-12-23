import configparser
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.machine_profiles import MachineProfile, ProfileStore, session_config


class TestMachineProfiles(unittest.TestCase):
    def test_password_round_trip_and_ip_edit(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / 'machines.ini')
            profile = MachineProfile.new(name='Borne été', host='192.168.1.40', password='root%#;:[]é')
            store.save([profile])
            self.assertEqual(store.load(), [profile])
            changed = replace(profile, host='192.168.1.52')
            store.save([changed])
            self.assertEqual(store.load(), [changed])
            backup = ProfileStore(store.path.with_suffix('.ini.bak')).load()
            self.assertEqual(backup, [profile])
            self.assertNotIn(profile.password, repr(profile))

    def test_damaged_and_externally_edited_files_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'machines.ini'
            path.write_text('broken config\n')
            store = ProfileStore(path)
            with self.assertRaises(ValueError):
                store.load()
            with self.assertRaises(ValueError):
                store.save([])
            self.assertEqual(path.read_text(), 'broken config\n')
            path.unlink()
            store.load()
            store.save([])
            path.write_text('[machine:x]\nname=External\nhost=192.168.1.4\n')
            with self.assertRaises(ValueError):
                store.save([])
            self.assertIn('External', path.read_text())

    def test_failed_atomic_replacement_keeps_previous_profiles(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / 'machines.ini')
            profile = MachineProfile.new(name='Borne', host='192.168.1.4')
            store.save([profile])
            original = store.path.read_bytes()
            import os
            real_replace = os.replace
            def fail_current(source, destination):
                if Path(destination) == store.path:
                    raise OSError('disk error')
                real_replace(source, destination)
            with patch('src.machine_profiles.os.replace', side_effect=fail_current):
                with self.assertRaises(OSError):
                    store.save([replace(profile, host='192.168.1.5')])
            self.assertEqual(store.path.read_bytes(), original)
            self.assertFalse(list(store.path.parent.glob('*.tmp')))

    def test_invalid_profiles_and_duplicates_do_not_modify_file(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / 'machines.ini')
            profile = MachineProfile.new(name='Borne', host='192.168.1.4')
            store.save([profile])
            before = store.path.read_bytes()
            for values in ({'host':'192.168.1.999'}, {'host':'x; reboot'}, {'port':0}, {'port':65536}, {'name':''}, {'password':'x\n[section]'}):
                with self.subTest(values=values), self.assertRaises(ValueError):
                    store.save([replace(profile, **values)])
            with self.assertRaises(ValueError):
                store.save([profile, replace(profile, id='other')])
            self.assertEqual(before, store.path.read_bytes())

    def test_concurrent_writer_lock_keeps_original_and_releases(self):
        from src.machine_profiles import _profile_lock
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / 'machines.ini')
            profile = MachineProfile.new(name='Borne', host='192.168.1.4')
            store.save([profile])
            before = store.path.read_bytes()
            with _profile_lock(store.path.with_suffix('.ini.lock')):
                with self.assertRaises(OSError):
                    store.save([replace(profile, host='192.168.1.5')])
            self.assertEqual(before, store.path.read_bytes())
            store.save([replace(profile, host='192.168.1.5')])
            self.assertEqual(store.load()[0].host, '192.168.1.5')

    def test_portable_build_includes_modules_and_saved_profiles(self):
        root = Path(__file__).resolve().parents[1]
        spec = (root / 'RBM.spec').read_text()
        build = (root / 'build_rbm.ps1').read_text()
        for module in ('machines_ui', 'machine_profiles', 'PIL._tkinter_finder'):
            self.assertIn(repr(module), spec)
            self.assertIn('--hidden-import=' + module, build)
        self.assertIn('--paths=src', build)
        self.assertIn('machines.example.ini', build)
        self.assertIn('"config' + chr(92) + 'machines.ini"', build)
        self.assertIn('ProfileStore(sys.argv[1]).load()', build)
        self.assertIn('Get-FileHash -LiteralPath $machinesTarget', build)
        profiles = ProfileStore(root / 'config/machines.example.ini').load()
        self.assertEqual(len(profiles), 2)
        self.assertTrue(all(profile.password == 'CHANGE_ME' for profile in profiles))

    def test_session_config_is_independent(self):
        base = configparser.ConfigParser(interpolation=None)
        base.read_dict({'SSH': {'host':'original', 'password':'original%'}, 'PATHS': {'remote_path':'/etc'}})
        first = session_config(base, MachineProfile.new(name='One', host='10.0.0.1', password='one%'))
        second = session_config(base, MachineProfile.new(name='Two', host='10.0.0.2', password='two%'))
        first['SSH']['host'] = 'edited'
        self.assertEqual(base['SSH']['host'], 'original')
        self.assertEqual(second['SSH']['host'], '10.0.0.2')
        self.assertEqual(second['SSH']['password'], 'two%')
