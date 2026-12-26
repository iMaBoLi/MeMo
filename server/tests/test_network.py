from cryptography import x509

from memo.network import ensure_certificate, is_local_client, rank_addresses


def test_wifi_ranks_before_virtual_adapters():
    found = [
        ("VirtualBox Host-Only", "192.168.56.1"),
        ("vEthernet (WSL)", "172.20.0.1"),
        ("Wi-Fi", "192.168.1.5"),
        ("Loopback", "127.0.0.1"),
        ("Ethernet", "8.8.8.8"),
    ]
    assert rank_addresses(found)[0] == "192.168.1.5"
    assert "8.8.8.8" not in rank_addresses(found)


def test_local_clients_only():
    assert is_local_client("192.168.1.4") and is_local_client("127.0.0.1")
    assert not is_local_client("8.8.8.8") and not is_local_client("testclient")


def test_certificate_is_reused_until_the_address_changes(tmp_path):
    def serial():
        return x509.load_pem_x509_certificate(path.read_bytes()).serial_number

    path, _ = ensure_certificate(tmp_path, ["192.168.1.5"])
    first = serial()
    ensure_certificate(tmp_path, ["192.168.1.5"])
    assert serial() == first
    ensure_certificate(tmp_path, ["192.168.1.9"])
    assert serial() != first
