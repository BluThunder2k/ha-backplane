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
