"""Bounded Bonjour browsing and independent, read-only connection checks."""
from dataclasses import dataclass
import ipaddress
import socket
import threading
import time


@dataclass(frozen=True)
class Device:
    name: str
    address: str
    service: str
    port: int
    hostname: str = ''


# These two service types are confirmed by the operator's Discovery screenshots.
CHARGER_SERVICE = '_charging-station._tcp.local.'
SFTP_SERVICE = '_sftp-ssh._tcp.local.'


def charging_stations(records):
    """Group service announcements by IPv4; PBX names are a family hint only."""
    addresses = {row.address for row in records if row.service == CHARGER_SERVICE
                 or row.name.upper().startswith('PBX-')
                 or row.hostname.upper().startswith('PBX-')}
    priority = {'_ssh._tcp.local.': 0, SFTP_SERVICE: 1, CHARGER_SERVICE: 2}
    chosen = {}
    for row in sorted(records, key=lambda row: (priority.get(row.service, 3), row.name.casefold())):
        if row.address in addresses:
            chosen.setdefault(row.address, row)
    return sorted(chosen.values(), key=lambda row: (row.name.casefold(), row.address))


def discover_devices(cancel, duration=8):
    # Optional at import time: old installs can still start RBM before upgrading.
    from zeroconf import Zeroconf, ZeroconfServiceTypes, ServiceBrowser, IPVersion
    records, lock = {}, threading.Lock()
    started = time.monotonic()
    zc = Zeroconf(ip_version=IPVersion.V4Only)
    browser = None
    try:
        types = ZeroconfServiceTypes.find(zc=zc, timeout=min(2, duration))
        if cancel.is_set():
            return []
        # Include common advertised services when service-type enumeration is filtered.
        types = sorted(set(sorted(types)[:27]) | {CHARGER_SERVICE, SFTP_SERVICE, '_ssh._tcp.local.', '_http._tcp.local.', '_https._tcp.local.'})
        class Listener:
            def add_service(self, client, type_, name):
                if cancel.is_set():
                    return
                info = client.get_service_info(type_, name, timeout=600)
                if info is None or cancel.is_set():
                    return
                for address in info.parsed_addresses(IPVersion.V4Only):
                    if ipaddress.ip_address(address).is_unspecified:
                        continue
                    record = Device(name.removesuffix('.' + type_), address, type_, info.port, info.server or '')
                    with lock:
                        if len(records) < 256:
                            records[(name, type_, address)] = record
            update_service = add_service
            def remove_service(self, client, type_, name):
                with lock:
                    for key in list(records):
                        if key[:2] == (name, type_):
                            del records[key]
        browser = ServiceBrowser(zc, types, listener=Listener())
        cancel.wait(max(0, duration - (time.monotonic() - started)))
        with lock:
            return sorted(records.values(), key=lambda item: (item.name.casefold(), item.address, item.service))
    finally:
        if browser:
            browser.cancel()
        zc.close()


def check_connection(host, port, cancel, login=None):
    """Never changes SSHManager state, accepts keys, reconnects or retries."""
    lines = []
    try:
        port = int(port)
    except (TypeError, ValueError):
        return ['Invalid host or port.']
    try:
        if not host or not 1 <= port <= 65535:
            return ['Invalid host or port.']
        if cancel.is_set():
            return []
        with socket.create_connection((host, int(port)), timeout=3) as connection:
            lines.append('TCP: port is reachable.')
            banner = b''
            deadline = time.monotonic() + 3
            while len(banner) < 1024 and not cancel.is_set():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                connection.settimeout(remaining)
                chunk = connection.recv(min(255, 1024 - len(banner)))
                if not chunk:
                    break
                banner += chunk
                if b'\n' in banner and any(line.startswith(b'SSH-') for line in banner.splitlines()):
                    break
            if not any(line.startswith(b'SSH-') for line in banner.splitlines()):
                return lines + ['SSH: no SSH greeting received. Verify the selected port.']
            lines.append('SSH: server greeting received.')
    except socket.gaierror:
        return ['DNS: unable to resolve the hostname. Verify the address or use Bonjour discovery.']
    except ConnectionRefusedError:
        return ['TCP: connection refused. Verify the SSH port and server service.']
    except (TimeoutError, socket.timeout):
        return lines + ['Timeout: no response. Check the address, network link and firewall.']
    except OSError:
        return lines + ['Network: connection could not be established. Check the network interface and route.']
    if cancel.is_set():
        return lines
    if login is None:
        return lines + ['Login not tested. Select the saved-credentials option to check authentication.']
    try:
        result, out, error = login()
    except Exception:
        return lines + ['Login check could not run. Verify the bundled SSH tools.']
    message = (out + '\n' + error).lower()
    if result == 0:
        lines.append('Login: saved credentials accepted.')
    elif any(word in message for word in ('access denied', 'authentication failed', 'permission denied')):
        lines.append('Login: authentication rejected. Verify username and password.')
    elif any(word in message for word in ('host key', 'hostkey', 'fingerprint')):
        lines.append('Login: host key needs verification. Connect normally to review it; no key was accepted by this check.')
    elif 'timeout' in message or 'timed out' in message:
        lines.append('Login: request timed out.')
    else:
        lines.append('Login failed. Verify the SSH tools and normal connection logs.')
    return lines
