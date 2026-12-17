"""Portable machine profiles. Never log credentials or overwrite damaged files."""
from __future__ import annotations

from contextlib import contextmanager
import configparser
import ipaddress
import os
from pathlib import Path
import re
import tempfile
import uuid
from dataclasses import dataclass, field


@dataclass(frozen=True)
class MachineProfile:
    id: str
    name: str
    host: str
    username: str = 'root'
    password: str = field(default='', repr=False)
    port: int = 22

    def validate(self):
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', self.id):
            raise ValueError('Identifiant de profil invalide.')
        if not self.name.strip() or len(self.name) > 80:
            raise ValueError('Indiquez un nom de 1 à 80 caractères.')
        if not self.username.strip():
            raise ValueError('Indiquez un utilisateur SSH.')
        try:
            ipaddress.ip_address(self.host)
        except ValueError:
            if not re.fullmatch(r'(?=.{1,253}$)[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?', self.host):
                raise ValueError('Adresse IP ou nom de machine invalide.') from None
            if re.fullmatch(r'[0-9.]+', self.host):
                raise ValueError('Adresse IP invalide.')
        if not isinstance(self.port, int) or not 1 <= self.port <= 65535:
            raise ValueError('Le port doit être compris entre 1 et 65535.')
        for value in (self.name, self.host, self.username, self.password):
            if any(character in value for character in ('\x00', '\r', '\n')):
                raise ValueError('Les champs doivent tenir sur une seule ligne.')
        if self.password != self.password.strip():
            raise ValueError('Les espaces au début ou à la fin du mot de passe ne sont pas pris en charge par le format INI.')
        return self

    @classmethod
    def new(cls, **values):
        return cls(id=uuid.uuid4().hex, **values).validate()


def _atomic_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.' + path.name, suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


@contextmanager
def _profile_lock(path):
    """OS releases this advisory lock on process exit, including a crash."""
    with open(path, 'a+b') as lock:
        acquired = False
        try:
            if os.name == 'nt':
                import msvcrt
                lock.seek(0, 2)
                if lock.tell() == 0:
                    lock.write(b'0')
                    lock.flush()
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            acquired = True
            yield
        finally:
            if acquired:
                if os.name == 'nt':
                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


class ProfileStore:
    def __init__(self, path):
        self.path = Path(path)
        self._loaded_bytes = None

    def load(self):
        if not self.path.exists():
            self._loaded_bytes = None
            return []
        raw = self.path.read_bytes()
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read_string(raw.decode('utf-8-sig'))
            profiles = []
            for section in parser.sections():
                if not section.startswith('machine:'):
                    raise ValueError('Section de profil inconnue.')
                values = parser[section]
                profiles.append(MachineProfile(
                    id=section[8:], name=values['name'], host=values['host'],
                    username=values.get('username', 'root'), password=values.get('password', ''),
                    port=values.getint('port', 22)).validate())
            if len({p.name.casefold() for p in profiles}) != len(profiles):
                raise ValueError('Noms de bornes en double.')
        except (ValueError, KeyError, configparser.Error, UnicodeError):
            raise ValueError('Le fichier machines.ini est invalide. Il a été conservé ; corrigez-le ou restaurez machines.ini.bak.') from None
        self._loaded_bytes = raw
        return profiles

    def save(self, profiles):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _profile_lock(self.path.with_suffix('.ini.lock')):
            return self._save_locked(profiles)

    def _save_locked(self, profiles):
        profiles = list(profiles)
        for profile in profiles:
            profile.validate()
        if len({p.id for p in profiles}) != len(profiles) or len({p.name.casefold() for p in profiles}) != len(profiles):
            raise ValueError('Chaque borne doit avoir un nom et un identifiant uniques.')
        current = self.path.read_bytes() if self.path.exists() else None
        if current != self._loaded_bytes:
            raise ValueError('machines.ini a été modifié ailleurs. Redémarrez RBM pour recharger les profils.')
        parser = configparser.ConfigParser(interpolation=None)
        for profile in profiles:
            parser['machine:' + profile.id] = dict(name=profile.name, host=profile.host,
                username=profile.username, password=profile.password, port=str(profile.port))
        import io
        output = io.StringIO()
        parser.write(output)
        new_bytes = output.getvalue().encode('utf-8')
        if current is not None:
            _atomic_write(self.path.with_suffix('.ini.bak'), current)
        _atomic_write(self.path, new_bytes)
        self._loaded_bytes = new_bytes


def session_config(base, profile):
    """Independent parser per session; the legacy config is never modified."""
    clone = configparser.ConfigParser(interpolation=None)
    clone.read_dict({section: dict(base[section]) for section in base.sections()})
    if 'SSH' not in clone:
        clone['SSH'] = {}
    clone['SSH'].update(host=profile.host, username=profile.username,
                        password=profile.password, port=str(profile.port))
    return clone
