"""Home-network access: find this computer's address and make its HTTPS certificate."""

import datetime as dt
import ipaddress
import os
from pathlib import Path

import ifaddr
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

# Adapters that a phone cannot reach.
_VIRTUAL = ("virtual", "vmware", "vbox", "hyper-v", "vethernet", "wsl", "docker", "br-", "veth")
_VIRTUAL += ("tun", "tap", "vpn", "wireguard", "loopback", "bluetooth")


def rank_addresses(found: list[tuple[str, str]]) -> list[str]:
    """Order (adapter name, IPv4) pairs, the most likely Wi-Fi or cable address first."""
    usable = []
    for adapter, text in found:
        address = ipaddress.ip_address(text)
        if not address.is_private or address.is_loopback or address.is_link_local:
            continue
        virtual = any(word in adapter.lower() for word in _VIRTUAL)
        usable.append((virtual, not text.startswith("192.168."), text))
    return [text for *_, text in sorted(usable)]


def lan_addresses() -> list[str]:
    found = [
        (adapter.nice_name, ip.ip)
        for adapter in ifaddr.get_adapters()
        for ip in adapter.ips
        if ip.is_IPv4
    ]
    return rank_addresses(found)


def is_local_client(host: str) -> bool:
    """Whether a connection comes from this computer or the home network."""
    try:
        address = ipaddress.ip_address(host.split("%")[0])
    except ValueError:
        return False
    return address.is_private or address.is_loopback or address.is_link_local


def _covers(certificate: x509.Certificate, addresses: list[str]) -> bool:
    names = certificate.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    covered = {str(ip) for ip in names.get_values_for_type(x509.IPAddress)}
    soon = dt.datetime.now(dt.UTC) + dt.timedelta(days=7)
    return set(addresses) <= covered and certificate.not_valid_after_utc > soon


def ensure_certificate(folder: Path, addresses: list[str]) -> tuple[Path, Path]:
    """Return (certificate, key) files, creating them when missing or out of date."""
    cert_path, key_path = folder / "cert.pem", folder / "key.pem"
    wanted = ["127.0.0.1", *addresses]
    if cert_path.is_file() and key_path.is_file():
        if _covers(x509.load_pem_x509_certificate(cert_path.read_bytes()), wanted):
            return cert_path, key_path

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "MeMo")])
    now = dt.datetime.now(dt.UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=1))
        .not_valid_after(now + dt.timedelta(days=397))
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.IPAddress(ipaddress.ip_address(ip)) for ip in wanted]
            ),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False
        )
        .sign(key, hashes.SHA256())
    )
    folder.mkdir(parents=True, exist_ok=True)
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    os.chmod(key_path, 0o600)
    cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path
