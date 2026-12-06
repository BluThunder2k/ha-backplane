<p align="center">
  <img src="images/banner.jpg" alt="Backplane - SNMP Monitor" width="100%">
</p>

<p align="center">
  <b>Your network switch, live in Home Assistant.</b><br>
  Front-panel view with link speed, live traffic, PoE, LACP trunks and LLDP neighbours - straight from SNMP.
</p>

<p align="center">
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Default-41BDF5.svg" alt="HACS Default"></a>
  <a href="https://github.com/mb26-dev/ha-backplane/releases"><img src=".github/badge-release.svg" alt="Release v0.7.1"></a>
  <img src="https://img.shields.io/badge/SNMP-v2c%20%7C%20v3-ffd700" alt="SNMP v2c | v3">
</p>

<p align="center">
  <img src="images/card-desktop.jpg" alt="Switch front panel with PoE, trunk, health and port details" width="900">
</p>

<p align="center">
  <img src="images/router-desktop.jpg" alt="Topology link between two switches and an OpenWrt router" width="900">
</p>

## Features

- **Front panel** - every port drawn like the real switch (odd/even rows, SFP cage), link LED coloured by speed (10M / 100M / 1G / 10G), activity LED blinking with real traffic, utilisation bar per port
- **PoE** - budget bar, powered ports with a bolt icon and per-port watts (HP/Aruba ProCurve)
- **Trunks** - static and LACP trunks (ifStackTable) highlighted around their member ports
- **LLDP** - neighbours per port (name and remote port), shown on the panel and in a list
- **Who is on which port** - the switch MAC table is matched with the devices Home Assistant already knows (and with the ARP table of a router), so a port shows *omv-qnap* instead of just *1 Gbit*
- **Topology** - devices in one card that see each other via LLDP are connected with an animated link line (ports, speed, live traffic)
- **Health score** - 0-100 per device with findings: hardware failures, PoE budget, rising error/CRC counters, flapping ports, half duplex, degraded trunks, saturated ports, broadcast storms, spanning-tree instability (loops), high CPU, recent reboots
- **PoE restart** - one button per PoE port power-cycles the connected device (camera, access point, phone); needs SNMP write access
- **Switch discovery** - neighbours found via LLDP (switches and routers with a management address) are offered as "Discovered" in Home Assistant, set up with the same SNMP credentials in one click
- **SFP transceivers** - temperature and optical transmit / receive levels per SFP port with health warnings for weak light and hot optics (HP/Aruba ProVision and MikroTik RouterOS)
- **Data volume per day** - GB received and sent today per port and per device, resets at local midnight and survives restarts; shown on the card, in the health report and as sensors
- **Per-port sensors** - receive / transmit rate and utilisation per port for long-term statistics (disabled by default, enable the ports you care about)
- **Health report** - `backplane.health_report` returns an e-mail ready HTML report (plus plain text and structured findings)
- **Hardware health** - power supply / fan status (HP/Aruba ProCurve)
- **Traffic chart** - last 60 minutes of switched traffic, seeded from the recorder
- **Port details** - tap a port: speed, in/out, utilisation, errors, VLAN, PoE, trunk, neighbour
- **VLAN view** - one tap colours every port by its VLAN (PVID), tagged VLANs appear as dots, the legend shows the VLAN names (Q-BRIDGE-MIB, trunk members inherit the VLANs of their trunk)
- **Reachability** - a connectivity entity per device with last contact and the outages of the last 24 h; when a device stops answering the card shows a clear OFFLINE panel over the last known state and the health report lists every outage
- **New device alerts** - `backplane_new_device` fires when an unknown MAC address shows up on an edge port (port, MAC, vendor, IP, Home Assistant name); uplinks and trunks are ignored, known addresses survive restarts, can be switched off in the options
- **Phone friendly** - one chassis with stacked port banks on narrow screens
- **Vendor badges** - 30+ vendors detected automatically, own logos per device possible
- **SNMP v2c and v3** - own async SNMP client (GET/GETBULK, USM with MD5/SHA/SHA-256 and AES-128/DES). No pysnmp, no blocking MIB loading, small UDP packets that also work over VPN tunnels
- **Automations** - `backplane_port_event` on link up/down and speed change, optional link entity per port
- **UI setup and reconfigure** - add a device with IP and community or v3 user; change connection settings later without deleting it; diagnostics download with secrets redacted

Tested with HP J9773A 2530-24G-PoEP (YA.16.11) and an OpenWrt router (Xiaomi AX3000T, net-snmp). Any device with IF-MIB works; PoE, LLDP and Q-BRIDGE data are used when the device provides them.

- **Routers / OpenWrt** - bridges, Wi-Fi, VPN and VLAN sub-interfaces are hidden automatically, the WAN port is highlighted and small devices get a single-row panel. CPU and uptime come from HOST-RESOURCES-MIB, so restarting `snmpd` is not mistaken for a reboot.

<p align="center">
  <img src="images/card-phone.jpg" alt="Switch on a phone" width="300">
  &nbsp;
  <img src="images/router-phone.jpg" alt="OpenWrt router on a phone" width="300">
</p>

## Installation

### HACS (recommended)

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mb26-dev&repository=ha-backplane&category=integration)

1. Open **HACS** in Home Assistant, search for **Backplane** and install it.
2. Restart Home Assistant.
3. **Settings → Devices & services → Add integration → Backplane**.

<details>
<summary>Not showing up in HACS yet? Add it as a custom repository</summary>

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/mb26-dev/ha-backplane`, type **Integration**.
2. Install **Backplane** and restart Home Assistant.

</details>

### Manual

Copy `custom_components/backplane` into your `config/custom_components/` folder and restart Home Assistant.

## Switch preparation

Enable SNMP with **read-only** access. Examples for HP/Aruba ProCurve:

SNMP v2c:
```
configure terminal
snmp-server community "your-ro-community" operator restricted
write memory
```

SNMP v3 (recommended):
```
configure terminal
snmpv3 enable
snmpv3 user "backplane" auth sha "auth-password" priv aes "priv-password"
snmpv3 group operatorauth user "backplane" sec-model ver3
write memory
```

Avoid leaving the factory `public` community with manager (write) rights enabled.

### Write access for PoE restart (optional)

The PoE restart buttons switch `pethPsePortAdminEnable` off and on again, which needs write access. Use a separate SNMPv3 user for that and enter it in Backplane instead of the read-only user:

```
configure terminal
snmpv3 user "backplane-rw" auth sha "auth-password" priv aes "priv-password"
snmpv3 group managerpriv user "backplane-rw" sec-model ver3
write memory
```

Without write access nothing breaks - pressing a button just shows that the switch refused the request.

## Setup

**Settings → Devices & services → Add integration → Backplane**, then enter:

| Field | Description |
|---|---|
| Host | IP or hostname of the switch |
| SNMP port | default 161 |
| SNMP version | v2c or v3 |
| Community | v2c read-only community |
| User / auth / privacy | v3 user, auth protocol (MD5, SHA-1, SHA-256) and password, privacy protocol (AES-128, DES, none) and password |
| Display name | optional, otherwise the switch's sysName |

Connection settings can be changed later with **⋮ → Reconfigure** on the device's integration entry.

### Discovered switches

Once one switch is set up, Backplane reads its LLDP neighbours. Every neighbour that announces itself as a bridge or router and sends a management IPv4 address shows up under **Settings → Devices & services → Discovered**. Confirming it tries the credentials of the switch that saw it; if they do not fit, the SNMP form opens for that device. Ignore a suggestion to hide it for good.

Options: polling interval (default 30 s, 10-600 s), port events on/off and an optional port filter (regular expression on the interface name, e.g. `^(wan|lan\d+)$`; empty = auto). Interface names, trunks, LLDP neighbours and VLANs are re-read every 10 minutes.

## Entities

<p align="center"><img src="images/device-page.jpg" alt="Backplane device in Home Assistant" width="700"></p>

| Entity | Description |
|---|---|
| `sensor.<switch>_backplane` | Ports up; attributes carry the full port map for the card (not stored in the recorder) |
| `sensor.<switch>_traffic_in` / `_traffic_out` | Total switched traffic in Mbit/s |
| `sensor.<switch>_ports_up` | Ports with link |
| `sensor.<switch>_cpu` | CPU load (HP/Aruba) |
| `sensor.<switch>_poe_power` / `_poe_budget` | PoE consumption and budget |
| `sensor.<switch>_last_boot` | Boot time |
| `sensor.<switch>_health` | Health score 0-100, attributes `grade`, `findings` |
| `binary_sensor.<switch>_connectivity` | On while the device answers SNMP; attributes `last_seen`, `since`, `outages_24h`, `downtime_24h_min`, `outages` |
| `binary_sensor.<switch>_health_problem` | On when there is a warning or critical finding |
| `binary_sensor.<switch>_power_supply` / `_fan` | Hardware problem (HP/Aruba) |
| `binary_sensor.<switch>_port_<n>_link` | Link state per port with speed, traffic, devices (disabled by default) |
| `sensor.<switch>_port_<n>_sfp_temperature` / `_sfp_transmit_power` / `_sfp_receive_power` | Transceiver temperature (°C) and optical levels (dBm), only for ports with an SFP (HP/Aruba ProVision and MikroTik RouterOS) |
| `sensor.<switch>_volume_today_in` / `_out` | Data volume today in GB (all physical ports, resets at midnight) |
| `sensor.<switch>_port_<n>_receive` / `_transmit` | Traffic per port in Mbit/s (disabled by default) |
| `sensor.<switch>_port_<n>_utilisation` | Port utilisation in % of link speed (disabled by default) |
| `button.<switch>_port_<n>_poe_restart` | Power-cycle PoE on the port for 5 s (disabled by default, needs write access) |

### Port events

`backplane_port_event` with `device`, `host`, `port`, `event` (`link_up`, `link_down`, `speed_change` + `old`/`new`, `poe_off`, `poe_on`):

```yaml
triggers:
  - trigger: event
    event_type: backplane_port_event
    event_data:
      device: core-switch
      port: "14"
      event: link_down
```

### New devices

`backplane_new_device` with `device`, `host`, `port`, `mac`, `vendor`, `name`, `ip` fires once for every MAC address that appears on an edge port for the first time. The first MAC table read after setup only learns the addresses that are already there. Ports that carry an LLDP switch neighbour, trunk members and uplinks with more than 8 addresses are skipped. Turn it off under *Configure* if you do not need it.

```yaml
alias: New device on the network
triggers:
  - trigger: event
    event_type: backplane_new_device
actions:
  - action: notify.mobile_app_phone
    data:
      title: New device on {{ trigger.event.data.device }}
      message: >-
        Port {{ trigger.event.data.port }}:
        {{ trigger.event.data.name or trigger.event.data.vendor or 'unknown' }}
        ({{ trigger.event.data.mac }}{{ ', ' ~ trigger.event.data.ip if trigger.event.data.ip else '' }})
```

### Outages

```yaml
alias: Switch offline
triggers:
  - trigger: state
    entity_id: binary_sensor.core_switch_connectivity
    to: "off"
    for: "00:02:00"
actions:
  - action: notify.mobile_app_phone
    data:
      message: Core switch does not answer SNMP any more
```

## Health report

`backplane.health_report` evaluates all Backplane devices and returns `html`, `text` and `devices` (score, grade, findings). Example - weekly report by e-mail:

```yaml
alias: Backplane weekly health report
triggers:
  - trigger: time
    at: "08:00:00"
conditions:
  - condition: time
    weekday: mon
actions:
  - action: backplane.health_report
    response_variable: report
  - action: notify.send_message
    target:
      entity_id: notify.my_mail
    data:
      title: Switch Health Report
      message: "{{ report.text }}"
```

<p align="center"><img src="images/health-report.jpg" alt="Health report e-mail" width="560"></p>

For an HTML mail use the SMTP integration's legacy notify action (`notify.<smtp_name>`) with `data: {html: "{{ report.html }}"}`.

Findings and thresholds:

| Level | Finding |
|---|---|
| critical | power supply / fan failure, PoE budget > 95 %, > 500 errors per hour on a port, trunk down, broadcast storm (≥ 5000 pkt/s on a port) |
| warning | PoE budget > 80 %, ≥ 10 errors per hour (incl. CRC), ≥ 3 link changes per hour, half duplex, trunk member down, CPU ≥ 80 %, port ≥ 95 % of link speed, ≥ 1000 broadcast pkt/s, ≥ 3 spanning-tree topology changes per hour, SFP receive level ≤ -20 dBm, SFP at ≥ 70 °C |
| info | reboot within 24 h, 10 Mbit link, port ≥ 80 % of link speed, a spanning-tree topology change in the last hour |

## Card

The card is bundled with the integration and loaded automatically - no extra resource needed.

```yaml
type: custom:backplane-card
entities:
  - sensor.core_switch_backplane
  - sensor.rack_switch_backplane
```

| Option | Description |
|---|---|
| `entity` / `entities` | one or more `sensor.*_backplane` entities |
| `sfp_ports` | number of SFP ports at the end (auto: 4 for 28/52-port switches) |
| `topology` | `false` hides the link diagram between devices |

Tap the **VLAN** chip in the header to colour the ports by VLAN. Untagged ports show their VLAN ID, tagged VLANs are drawn as dots under the port:

<p align="center"><img src="images/vlan-view.jpg" alt="VLAN view" width="900"></p>

When a device stops answering, the card switches to an OFFLINE panel with the time of the outage and the last contact, and dims the last known front panel:

<p align="center"><img src="images/offline.jpg" alt="Device offline" width="900"></p>

The card has a visual editor (device picker):

<p align="center"><img src="images/card-editor.jpg" alt="Card editor" width="420"></p>

### Vendor badges

Backplane recognises the vendor from `sysObjectID` and `sysDescr` and shows it as a gold badge on the panel. Detected out of the box:

Cisco · Cisco Meraki · HPE Aruba · HPE Comware · Juniper · Arista · Netgear · TP-Link (JetStream / Omada) · D-Link · Zyxel · Ubiquiti (UniFi / EdgeSwitch) · MikroTik · Huawei · Dell · Fortinet · Ruckus · Brocade · Extreme Networks · Alcatel-Lucent · Allied Telesis · Linksys · QNAP · Synology · Moxa · Hirschmann · Siemens · ZTE · 3Com · OpenWrt · pfSense · OPNsense · GL.iNet · Cudy

Backplane does not ship vendor logos. To show one, put your own image under `/config/www/` and set `logo:` for that entry (see below). `brand:` overrides the detected name.

Per entry in `entities` you can also set `name`, `sfp_ports`, `port_names` (e.g. `{"14": "NAS"}`), `brand`, `model` (panel labels) and `logo` (image URL, e.g. `/local/logos/vendor.png`, shown on the panel instead of the brand text):

```yaml
type: custom:backplane-card
entities:
  - entity: sensor.core_switch_backplane
    name: Core switch
    sfp_ports: 4
  - entity: sensor.router_backplane
    name: Router
    brand: Xiaomi
    model: AX3000T · OpenWrt
```

### OpenWrt

```
apk add snmpd        # OpenWrt 25.x (opkg install snmpd on 24.x)
/etc/init.d/snmpd enable && /etc/init.d/snmpd start
```

## Support

If Backplane is useful to you, you can support the work on [Ko-fi](https://ko-fi.com/mb26dev).

## License

MIT
