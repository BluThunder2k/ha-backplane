"""Tests for reachability, new-device detection, VLAN membership and uptime (0.9.0)."""

import importlib

mibs = importlib.import_module("backplane.mibs")
reach = importlib.import_module("backplane.reach")
health = importlib.import_module("backplane.health")


def _base(**extra):
    data = {
        "system": {"uptime": 10 * 86400, "cpu": 3, "host": "10.0.0.2", "model": "X", "firmware": "1"},
        "ports": [],
        "poe": None,
        "sensors": [],
        "totals": {"in": 0, "out": 0, "up": 0, "total": 0},
    }
    data.update(extra)
    return data


def test_portlist_bits_are_msb_first():
    assert mibs.portlist(bytes([0b10000001, 0b01000000])) == [1, 8, 10]
    assert mibs.portlist(None) == []


def test_vlan_membership_untagged_and_tagged():
    egress = {1: bytes([0b11100000]), 20: bytes([0b00100000]), 30: bytes([0b00110000])}
    untagged = {1: bytes([0b11000000]), 20: bytes([0]), 30: bytes([0b00010000])}
    result = mibs.vlan_membership(egress, untagged, {1: 1, 2: 2, 3: 3, 4: 4})
    assert result[1] == {"u": [1], "t": []}
    assert result[3] == {"u": [], "t": [1, 20, 30]}
    assert result[4] == {"u": [30], "t": []}


def test_vlan_membership_maps_bridge_port_to_ifindex():
    result = mibs.vlan_membership({5: bytes([0b10000000])}, {5: bytes([0b10000000])}, {1: 1001})
    assert result == {1001: {"u": [5], "t": []}}


def test_uptime_prefers_host_resources():
    # snmpd restarted 60 s ago, host up for 3 days
    assert mibs.uptime_seconds(6000, 3 * 86400 * 100) == 3 * 86400
    assert mibs.uptime_seconds(6000, None) == 60
    assert mibs.uptime_seconds(6000, 0) == 60
    assert mibs.uptime_seconds(None, None) is None


def test_reachability_outage_cycle():
    r = reach.Reachability()
    r.ok(1000)
    r.fail(1030)
    r.fail(1060)
    snap = r.snapshot(1100)
    assert snap["online"] is False
    assert snap["down_now"] == 70
    assert snap["outages_24h"] == 1
    r.ok(1200)
    snap = r.snapshot(1200)
    assert snap["online"] is True
    assert snap["last_seen"] == 1200
    assert snap["outages"] == [[1030, 1200]]
    assert snap["down_24h"] == 170


def test_reachability_prunes_after_24h_and_restores():
    r = reach.Reachability()
    r.ok(0)
    r.fail(10)
    r.ok(20)
    r.ok(10 + 25 * 3600)
    assert r.snapshot(10 + 25 * 3600)["outages_24h"] == 0
    stored = {"last_seen": 500.0, "outages": [[400.0, None]]}
    restored = reach.Reachability()
    restored.restore(stored, 600.0)
    assert restored.outages == [[400.0, 500.0]]


def test_new_macs_only_on_edge_ports():
    known = {"aa:aa:aa:aa:aa:01": {}}
    fdb = {1: ["aa:aa:aa:aa:aa:01", "aa:aa:aa:aa:aa:02"], 24: ["aa:aa:aa:aa:aa:03"]}
    assert reach.find_new_macs(known, fdb, {1}) == [(1, "aa:aa:aa:aa:aa:02")]
    reach.remember_macs(known, fdb, {1: "1", 24: "24"}, 100)
    assert set(known) == {"aa:aa:aa:aa:aa:01", "aa:aa:aa:aa:aa:02", "aa:aa:aa:aa:aa:03"}
    assert known["aa:aa:aa:aa:aa:03"]["p"] == "24"
    assert reach.find_new_macs(known, fdb, {1, 24}) == []


def test_offline_is_critical_and_hides_reboot():
    data = _base(system={"uptime": 60, "cpu": 1}, conn={"online": False, "down_now": 600})
    findings = health.evaluate(data)["findings"]
    codes = {f["code"]: f["level"] for f in findings}
    assert codes == {"offline": "critical"}
    assert "10 min" in findings[0]["msg"]


def test_outages_in_24h_levels():
    short = health.evaluate(_base(conn={"online": True, "outages_24h": 1, "down_24h": 40}))
    long = health.evaluate(_base(conn={"online": True, "outages_24h": 3, "down_24h": 900}))
    assert [(f["code"], f["level"]) for f in short["findings"]] == [("outage", "info")]
    assert [(f["code"], f["level"]) for f in long["findings"]] == [("outage", "warning")]
    assert "3 outages" in long["findings"][0]["msg"]


def test_report_shows_outages():
    dev = _base(conn={"online": True, "outages_24h": 2, "down_24h": 120})
    dev["health"] = health.evaluate(dev)
    dev["title"] = "demo-sw01"
    html_doc, text = health.render_report([dev])
    assert "Outages 24 h" in html_doc
    assert "outages 24 h: 2" in text
