"""Reachability tracking and new-device detection (no Home Assistant imports)."""

from __future__ import annotations

from typing import Any

from .const import MAX_KNOWN_MACS, OUTAGE_WINDOW_S


class Reachability:
    """Tracks whether a device answers SNMP and its outages in the last 24 h."""

    def __init__(self) -> None:
        self.online: bool | None = None
        self.last_seen: float | None = None
        self.since: float | None = None
        self.outages: list[list[float | None]] = []

    def ok(self, now: float) -> None:
        """A poll succeeded."""
        if self.online is False and self.outages and self.outages[-1][1] is None:
            self.outages[-1][1] = now
        if self.online is not True:
            self.since = now
        self.online = True
        self.last_seen = now
        self._prune(now)

    def fail(self, now: float) -> None:
        """A poll failed (timeout, network or SNMP error)."""
        if self.online is not False:
            start = now
            self.outages.append([start, None])
            self.since = start
        self.online = False
        self._prune(now)

    def _prune(self, now: float) -> None:
        cutoff = now - OUTAGE_WINDOW_S
        self.outages = [o for o in self.outages if o[1] is None or o[1] >= cutoff]

    def snapshot(self, now: float) -> dict[str, Any]:
        """State for the card, the entities and the health evaluation."""
        cutoff = now - OUTAGE_WINDOW_S
        down = 0.0
        for start, end in self.outages:
            down += (end if end is not None else now) - max(start, cutoff)
        return {
            "online": self.online is not False,
            "last_seen": int(self.last_seen) if self.last_seen else None,
            "since": int(self.since) if self.since else None,
            "outages_24h": len(self.outages),
            "down_24h": int(max(0.0, down)),
            "down_now": int(now - self.since) if self.online is False and self.since else 0,
            "outages": [
                [int(start), int(end) if end is not None else None]
                for start, end in self.outages[-10:]
            ],
        }

    def to_dict(self) -> dict[str, Any]:
        return {"last_seen": self.last_seen, "outages": self.outages}

    def restore(self, stored: dict[str, Any] | None, now: float) -> None:
        if not stored:
            return
        self.last_seen = stored.get("last_seen")
        outages = []
        for item in stored.get("outages") or []:
            if isinstance(item, list) and len(item) == 2:
                start, end = item
                # an outage still open at shutdown ends at the last stored contact
                outages.append([start, end if end is not None else (self.last_seen or start)])
        self.outages = outages
        self._prune(now)


def find_new_macs(
    known: dict[str, Any],
    fdb: dict[int, list[str]],
    eligible: set[int],
) -> list[tuple[int, str]]:
    """MACs not seen before that sit on an edge port (not an uplink or trunk)."""
    found = []
    for if_index in sorted(fdb):
        if if_index not in eligible:
            continue
        for mac in fdb[if_index]:
            if mac not in known:
                found.append((if_index, mac))
    return found


def remember_macs(
    known: dict[str, Any],
    fdb: dict[int, list[str]],
    port_names: dict[int, str],
    now: float,
) -> None:
    """Add every MAC of the table to ``known`` (keeps the newest MAX_KNOWN_MACS)."""
    for if_index, macs in fdb.items():
        for mac in macs:
            entry = known.get(mac)
            if entry is None:
                known[mac] = {"p": port_names.get(if_index, str(if_index)), "t": int(now), "s": int(now)}
            else:
                entry["s"] = int(now)
    if len(known) > MAX_KNOWN_MACS:
        oldest = sorted(known, key=lambda m: known[m].get("s", 0))
        for mac in oldest[: len(known) - MAX_KNOWN_MACS]:
            del known[mac]
