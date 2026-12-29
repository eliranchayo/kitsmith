"""Check HTTPS certificates against the operating system's trust store (macOS keychain, Windows store).

Python ships its own certificate list, so on a network that inspects HTTPS (company proxy, some VPNs and
antivirus) downloads fail with CERTIFICATE_VERIFY_FAILED even though the browser works. truststore keeps
verification on and only changes which list it trusts: the same one the browser uses.
"""

_done = False


def use_system_certificates() -> None:
    global _done
    if _done:
        return
    _done = True
    try:
        import truststore

        truststore.inject_into_ssl()
    except Exception:  # noqa: BLE001 - fall back to Python's own list
        pass
