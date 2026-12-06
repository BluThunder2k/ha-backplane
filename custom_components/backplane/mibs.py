"""Small parsers for MIB values (no Home Assistant imports, unit-testable)."""

from __future__ import annotations

from typing import Any

from .const import XCVR_NO_LIGHT


def lldp_ipv4(suffix: tuple[int, ...]) -> str | None:
    """IPv4 address from an lldpRemManAddrTable index, if it is one."""
    # index: timeMark, localPort, remIndex, addrSubtype, addrLen, addr...
    if len(suffix) == 9 and suffix[3] == 1 and suffix[4] == 4:
        return ".".join(str(octet) for octet in suffix[5:9])
    return None


def xcvr_value(value: Any) -> float | None:
    """Convert a thousandths-unit transceiver reading, None when absent/dark."""
    if not isinstance(value, int) or value == XCVR_NO_LIGHT:
        return None
    return round(value / 1000, 2)


def portlist(bitmap: Any) -> list[int]:
    """Bridge port numbers set in a Q-BRIDGE PortList (port 1 = MSB of octet 1)."""
    if not isinstance(bitmap, (bytes, bytearray)):
        return []
    ports = []
    for octet_index, octet in enumerate(bitmap):
        for bit in range(8):
            if octet & (0x80 >> bit):
                ports.append(octet_index * 8 + bit + 1)
    return ports


def vlan_membership(
    egress: dict[int, Any],
    untagged: dict[int, Any],
    bridge_to_if: dict[int, int],
) -> dict[int, dict[str, list[int]]]:
    """Per ifIndex the untagged ('u') and tagged ('t') VLAN IDs.

    ``egress``/``untagged`` map VLAN ID -> PortList bitmap. Bridge ports without
    a dot1dBasePortIfIndex entry are taken as ifIndex (common on small switches).
    """
    result: dict[int, dict[str, list[int]]] = {}
    for vid in sorted(egress):
        members = set(portlist(egress[vid]))
        plain = set(portlist(untagged.get(vid)))
        for bridge_port in sorted(members | plain):
            if_index = bridge_to_if.get(bridge_port, bridge_port)
            entry = result.setdefault(if_index, {"u": [], "t": []})
            key = "u" if bridge_port in plain else "t"
            if vid not in entry[key]:
                entry[key].append(vid)
    return result


def uptime_seconds(sys_ticks: Any, hr_ticks: Any) -> float | None:
    """Device uptime in seconds, preferring hrSystemUptime over sysUpTime.

    sysUpTime restarts with the SNMP agent (e.g. after ``snmpd`` is restarted on
    Linux/OpenWrt); hrSystemUptime counts since the host booted.
    """
    if isinstance(hr_ticks, int) and hr_ticks > 0:
        return hr_ticks / 100
    if isinstance(sys_ticks, int):
        return sys_ticks / 100
    return None
