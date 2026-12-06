"""Small parsers for MIB values (no Home Assistant imports, unit-testable)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .const import MIKROTIK_OPTICAL, XCVR_NO_LIGHT

_OPTICAL_NAME = 2
_OPTICAL_WAVELENGTH = 5
_OPTICAL_TEMPERATURE = 6
_OPTICAL_TX_POWER = 9
_OPTICAL_RX_POWER = 10
_OPTICAL_MODULE_PRESENT = 13
_OPTICAL_PART_NUMBER = 14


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


@dataclass(frozen=True)
class MikrotikOptic:
    """Discovered RouterOS optical row and its readable fields."""

    index: int
    label: str
    columns: tuple[int, ...]
    wavelength: int | None

    def poll_oids(self) -> list[tuple[int, ...]]:
        """Query only the columns implemented by the device."""
        return [MIKROTIK_OPTICAL + (column, self.index) for column in self.columns]

    def readings(self, values: dict[tuple[int, ...], Any]) -> dict[str, Any] | None:
        """Return the same temperature and power fields as the ProCurve poller."""
        row = {column: values.get(MIKROTIK_OPTICAL + (column, self.index)) for column in self.columns}
        if row.get(_OPTICAL_MODULE_PRESENT) == 0:
            return None
        temperature = row.get(_OPTICAL_TEMPERATURE)
        tx = xcvr_value(row.get(_OPTICAL_TX_POWER))
        rx = xcvr_value(row.get(_OPTICAL_RX_POWER))
        if self.wavelength in (0, 65535):
            # Copper/DAC modules can report zero in unsupported optical columns.
            tx = None if tx == 0 else tx
            rx = None if rx == 0 else rx
        return {
            "type": self.label,
            "t": temperature if isinstance(temperature, int) else None,
            "tx": tx,
            "rx": rx,
        }


def mikrotik_optics(
    table: dict[tuple[int, ...], Any], interfaces: dict[str, int],
) -> dict[int, MikrotikOptic]:
    """Map RouterOS optical rows to IF-MIB ports by interface name."""
    result: dict[int, MikrotikOptic] = {}
    for suffix, name in table.items():
        if len(suffix) != 2 or suffix[0] != _OPTICAL_NAME or not isinstance(name, bytes):
            continue
        index = suffix[1]
        if_index = interfaces.get(name.decode("utf-8", errors="replace").strip("\x00").strip())
        presence_key = (_OPTICAL_MODULE_PRESENT, index)
        if if_index is None or table.get(presence_key) == 0:
            continue
        metrics = tuple(
            column for column in (_OPTICAL_TEMPERATURE, _OPTICAL_TX_POWER, _OPTICAL_RX_POWER)
            if (column, index) in table
        )
        if not metrics:
            continue
        part = table.get((_OPTICAL_PART_NUMBER, index))
        label = part.decode("utf-8", errors="replace").strip("\x00").strip() if isinstance(part, bytes) else ""
        columns = metrics + ((_OPTICAL_MODULE_PRESENT,) if presence_key in table else ())
        result[if_index] = MikrotikOptic(
            index, label or "SFP", columns, table.get((_OPTICAL_WAVELENGTH, index)),
        )
    return result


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
