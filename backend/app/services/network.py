"""Best-effort LAN IPv4 detection with an explicit ambiguity signal."""

from __future__ import annotations

import ipaddress
import socket


def _usable_private(address: str) -> bool:
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return False
    private_ranges = (ipaddress.ip_network("10.0.0.0/8"), ipaddress.ip_network("172.16.0.0/12"), ipaddress.ip_network("192.168.0.0/16"))
    return parsed.version == 4 and any(parsed in network for network in private_ranges)


def network_info() -> dict:
    candidates: list[str] = []
    try:
        for family, _, _, _, sockaddr in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_DGRAM):
            if family == socket.AF_INET and _usable_private(sockaddr[0]) and sockaddr[0] not in candidates:
                candidates.append(sockaddr[0])
    except OSError:
        pass

    # UDP connect selects the OS route but sends no packet. It works without internet access.
    selected = None
    probe = None
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("192.0.2.1", 9))
        source = probe.getsockname()[0]
        if _usable_private(source):
            selected = source
            if source not in candidates:
                candidates.insert(0, source)
    except OSError:
        pass
    finally:
        if probe is not None:
            probe.close()

    if selected is None and len(candidates) == 1:
        selected = candidates[0]
    return {
        "addresses": [{"address": address, "selected": address == selected} for address in candidates],
        "selected_address": selected,
        "requires_manual_selection": len(candidates) > 1 and selected is None,
    }
