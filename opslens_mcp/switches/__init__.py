"""Read-only switch profiles. Inputs select prevalidated objects, never CLI fragments."""

import re

TOOLS = {
    "overview": "Device version, CPU, memory, hardware and port summary. Start here for a switch.",
    "health": "Read fan, temperature and power status indicators.",
    "interfaces": "Port table, speed, duplex and counters. Optional port must match a locally mapped name.",
    "optical": "Read one mapped transceiver. Only compare power with device-reported alarm thresholds.",
    "traffic": "Two counter readings on a mapped port. sample_seconds is 1..10. Negative changes invalidate the sample.",
    "vlan": "Read VLAN membership and port mode indicators.",
    "stp": "Read spanning tree roles and states. Blocking alone does not prove a loop.",
    "aggregation": "Read aggregation groups, LACP and member status.",
    "logs": "Classified switch log events in device order. No raw text.",
    "incident": "Port evidence, two counter readings, optics and event history for one mapped port. Distinguish current from historical evidence.",
}
VENDORS = ("ruijie", "h3c", "huawei", "cisco")
# Tuples are ordered by VENDORS. No write, shell, diagnostic probe or mode-change commands.
CLI = {
    "version": ("show version", "display version", "display version", "show version"),
    "cpu": ("show cpu", "display cpu-usage", "display cpu-usage", "show processes cpu"),
    "ram": ("show memory", "display memory", "display memory-usage", "show processes memory"),
    "fans": ("show fan", "display fan", "display fan", "show env all"),
    "supply": ("show power", "display power", "display power", None),
    "thermal": ("show temperature", "display environment", "display temperature", None),
    "ports": (
        "show interfaces status",
        "display interface brief",
        "display interface brief",
        "show interfaces status",
    ),
    "detail": (
        "show interfaces {}",
        "display interface {}",
        "display interface {}",
        "show interfaces {}",
    ),
    "dom": (
        "show interfaces {} transceiver",
        "display transceiver diagnosis interface {}",
        "display transceiver interface {} verbose",
        "show interfaces {} transceiver detail",
    ),
    "vlan_table": ("show vlan", "display vlan brief", "display vlan", "show vlan brief"),
    "trunks": (
        "show interfaces switchport",
        "display port trunk",
        "display port vlan",
        "show interfaces trunk",
    ),
    "tree": ("show spanning-tree", "display stp brief", "display stp brief", "show spanning-tree"),
    "bundle": (
        "show aggregatePort summary",
        "display link-aggregation summary",
        "display eth-trunk",
        "show etherchannel summary",
    ),
    "buffer": ("show logging", "display logbuffer", "display logbuffer", "show logging"),
}
PLAN = {
    "overview": "version cpu ram fans supply thermal ports",
    "health": "fans supply thermal",
    "interfaces": "ports",
    "optical": "dom",
    "traffic": "detail repeat",
    "vlan": "vlan_table trunks",
    "stp": "tree",
    "aggregation": "bundle",
    "logs": "buffer",
    "incident": "ports buffer dom detail repeat",
}
SAMPLED = {"traffic", "incident"}
TARGETED = SAMPLED | {"optical", "interfaces"}
PORT = r"(?:Ethernet|[TFX]?GE|Gi|Te|Fa|Eth|XGigabitEthernet|(?:Fast|Gigabit|TenGigabit|Ten-Gigabit|TwentyFiveGig|FortyGigabit|HundredGigabit)Ethernet|(?:10|25|40|100)GE|Twenty-FiveGigE|FortyGigE|HundredGigE) ?[0-9]{1,4}(?:/[0-9]{1,4}){1,3}"


def profile(vendor, ports):
    if (
        vendor not in VENDORS
        or not isinstance(ports, list)
        or len(ports) > 96
        or any(not isinstance(p, str) or not re.fullmatch(PORT, p, re.I | re.ASCII) for p in ports)
    ):
        raise ValueError("Unknown switch vendor or invalid device.ports")
    if len({p.lower().replace(" ", "") for p in ports}) != len(ports):
        raise ValueError("Duplicate port")
    return dict(vendor=vendor, ports=ports)


def example(vendor):
    return profile(
        vendor,
        [
            {
                "ruijie": "GigabitEthernet 0/8",
                "h3c": "GigabitEthernet 1/0/8",
                "huawei": "GigabitEthernet 0/0/8",
                "cisco": "GigabitEthernet1/0/8",
            }[vendor]
        ],
    )


def request(device, tool, *, port=None, sample_seconds=None):
    if tool not in TOOLS:
        raise ValueError("Unknown switch tool")
    if port is not None and (tool not in TARGETED or port not in device["ports"]):
        raise ValueError("Select an exact locally mapped device port")
    if sample_seconds is not None and (
        tool not in SAMPLED or type(sample_seconds) is not int or not 1 <= sample_seconds <= 10
    ):
        raise ValueError("Expected a sample interval of 1..10 seconds")
    if tool in TARGETED - {"interfaces"} and port is None:
        if not device["ports"]:
            raise ValueError("Map device.ports in local TOML first")
        port = device["ports"][0]
    keys = PLAN[tool] + (" detail" if tool == "interfaces" and port else "")
    vendor = device["vendor"]
    commands = {}
    for k in keys.split():
        template = CLI["detail" if k == "repeat" else k][VENDORS.index(vendor)]
        if template:
            commands[k] = template.format(port)
    return dict(
        tool=tool, port=port, vendor=vendor, commands=commands, interval=sample_seconds or 3
    )
