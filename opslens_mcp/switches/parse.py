"""Project recognized device output onto bounded, typed evidence. Never forward CLI text."""

import re

from . import PORT

NUM = r"[-+]?\d{1,7}(?:\.\d{1,5})?"
IFACE = re.compile(rf"(?<![\w/])({PORT})(?![\w/])", re.I | re.ASCII)
RX = re.compile(r"(?:rx|receive)(?: optical)? power", re.I)
TIME = re.compile(
    r"(?:[A-Z][a-z]{2} +\d{1,2}(?: +\d{4})?|\d{4}[-/]\d\d[-/]\d\d)?[ T]*\d{1,2}:\d\d:\d\d(?:\.\d{1,6})?"
)
ERROR = r"(?im)^\s*(?:%?\s*(?:invalid input|ambiguous|incomplete|unknown command|unrecognized|authorization failed|permission denied|command denied|access denied|error:|wrong parameter)|错误|权限不足)"
COUNTERS = (
    "crc",
    "rx_errors",
    "tx_errors",
    "rx_drops",
    "tx_drops",
    "rx_bytes",
    "tx_bytes",
    "broadcasts",
    "flaps",
)


def canon(port):
    if not port:
        return ""
    kind, number = re.fullmatch(r"([a-zA-Z-]+|\d+GE) *([\d/]+)", port, re.I).groups()
    key = kind.lower()
    for group in (
        ("gi", "ge", "gigabitethernet"),
        ("te", "ten-gigabitethernet", "tengigabitethernet", "xgigabitethernet", "xge", "10ge"),
        ("eth", "ethernet"),
        ("fa", "fastethernet"),
    ):
        if key in group:
            key = group[0]
    return key + number


def ports(raw):
    table = {}
    for line in raw.splitlines():
        match = IFACE.match(line.strip())
        if not match:
            continue
        port = match[1]
        rest = line.strip()[match.end() :]
        state = re.search(
            r"(?<!\S)(connected|notconnect|err-disabled|disabled|administratively down|adm|block|up|[*]?down|a-down)(?=\s|$)",
            rest,
            re.I,
        )
        if not state:
            continue
        code = state[1].lower()
        info = {
            "port": port,
            "state": "up"
            if code in ("connected", "up")
            else "down"
            if code in ("down", "notconnect")
            else "disabled"
            if code != "err-disabled"
            else "fault",
        }
        suffix = rest[state.end() :]
        if m := re.search(r"\b(full|half|a-full|a-half|[fh])\b", suffix, re.I):
            info["duplex"] = m[1]
        # IOS status puts VLAN before duplex. A VLAN such as 100 is not a speed.
        if code in ("connected", "notconnect", "err-disabled", "disabled"):
            suffix = suffix[m.end() :] if m else ""
        if rate := re.match(
            r"\s*(?:a-)?(\d{1,6}(?:\.\d+)?[GMT](?:bps)?|10|100|1000|10000)(?=\s|$)", suffix, re.I
        ):
            info["speed"] = rate[1]
        table[canon(port)] = info
    return (
        {"ports": list(table.values())[:128], "omitted": max(0, len(table) - 128)} if table else {}
    )


def detail(raw, port):
    data = {}
    if any(canon(p) != canon(port) for p in IFACE.findall(raw)):
        return {}
    patterns = {
        "crc": r"\b(?:CRC(?: errors?)?\s*[:=]\s*([0-9]+)|(\d+) +CRC\b)",
        "rx_errors": r"(\d+)\s+input errors|(?:input|total) errors?\s*:\s*(\d+)",
        "tx_errors": r"(\d+)\s+output errors|output errors?\s*:\s*(\d+)",
        "rx_drops": r"(?:input drops|input discards)\s*:\s*(\d+)|input queue:\s*\d+/\d+/(\d+)",
        "tx_drops": r"(?:output drops|output discards)\s*:\s*(\d+)",
        "rx_bytes": r"(\d+) bytes input|\d+ packets input,\s*(\d+) bytes|\binput\s*:\s*\d+\s+packets,?\s*(\d+) bytes",
        "tx_bytes": r"(\d+) bytes output|\d+ packets output,\s*(\d+) bytes|\boutput\s*:\s*\d+\s+packets,?\s*(\d+) bytes",
        "broadcasts": r"received\s+(\d+) broadcasts|broadcast(?:s)?\s*:\s*(\d+)",
        "flaps": r"(\d+) carrier transitions|link flaps\s*:\s*(\d+)",
        "input_bps": r"input(?: rate)?\s*:?\s*(\d+) bits/sec",
        "output_bps": r"output(?: rate)?\s*:?\s*(\d+) bits/sec",
    }
    for key, pattern in patterns.items():
        if m := re.search(pattern, raw, re.I):
            v = next(v for v in m.groups() if v)
            if len(v) <= 20:
                data[key] = int(v)
    if m := re.search(r"\b(full|half)[ -]duplex", raw, re.I) or re.search(
        r"duplex\s*:\s*(full|half)\b", raw, re.I
    ):
        data["duplex"] = m[1].lower()
    if m := re.search(r"(?:line protocol is|current state\s*:|is)\s*(up|down)\b", raw, re.I):
        data["state"] = m[1].lower()
    if m := re.search(
        r"(?:Speed\s*:\s*|\bduplex,\s*|^\s*(?=\d+[GM]bps,\s*(?:full|half)-duplex))(\d{1,6})\s*(G|M)?(?:b(?:it)?/?s|bps)?\b",
        raw,
        re.I | re.M,
    ):
        data["speed_mbps"] = int(m[1]) * (1000 if (m[2] or "").upper() == "G" else 1)
    if m := re.search(
        r"(?:last clearing[^:\n]*?counters\"?\s*|last clearing time\s*:\s*)(never|\d{4}[-/]\d\d[-/]\d\d +\d\d:\d\d:\d\d)",
        raw,
        re.I,
    ):
        data["cleared"] = m[1]
    return data


def optical(raw, port):
    if any(canon(p) != canon(port) for p in IFACE.findall(raw)):
        return {}
    data = {}
    fields = ("temperature_c", "voltage_v", "bias_ma", "rx_dbm", "tx_dbm")
    # Comware / RGOS single-lane table. Keep alarm and warning thresholds separate.
    section = "now"
    table = False
    axis = None
    for line in raw.splitlines():
        s = line.strip().lower()
        if "warning threshold" in s:
            section = "warning"
        if "alarm threshold" in s:
            section = "alarm"
        if "temp" in s and "voltage" in s and "bias" in s and "rx" in s and "tx" in s:
            table = "dbm" in s and s.index("rx") < s.index("tx")
            continue
        if table and (m := re.fullmatch(rf"(?:(high|low)\s*:?\s*)?({NUM}(?:\s+{NUM}){{4}})", s)):
            values = [float(x) for x in m[2].split()]
            if not m[1] and section == "now":
                if "rx_dbm" in data:
                    return {}
                data.update(zip(fields, values, strict=True))
            elif m[1] and section == "alarm":
                data[f"rx_{m[1]}_dbm"] = values[3]
                data[f"tx_{m[1]}_dbm"] = values[4]
        # VRP verbose labeled values.
        if m := re.fullmatch(rf"([^:=]{{1,80}})[:=]\s*({NUM})(?:\s*dbm)?", s):
            label = m[1]
            if "warning" in label:
                continue
            if "power" in label and "dbm" in s:
                direction = (
                    "rx" if RX.search(label) else "tx" if re.search("tx|transmit", label) else None
                )
                if not direction:
                    continue
                bound = "_low" if "low" in label else "_high" if "high" in label else ""
                if "threshold" in label and not bound:
                    continue
                data[direction + bound + "_dbm"] = float(m[2])
            elif "threshold" not in label:
                for token, key in (
                    ("temperature", "temperature_c"),
                    ("voltage", "voltage_v"),
                    ("bias", "bias_ma"),
                ):
                    if token in label:
                        data[key] = float(m[2])
        # IOS DOM detail: current, high alarm, high warning, low warning, low alarm.
        if "temperature" in s:
            axis = "temperature_c"
        elif "voltage" in s:
            axis = "voltage_v"
        elif "current" in s and "ma" in s:
            axis = "bias_ma"
        elif "transmit" in s or "tx power" in s:
            axis = "tx_dbm"
        elif "receive" in s or "rx power" in s:
            axis = "rx_dbm"
        iface = IFACE.match(line.strip())
        if axis and iface and canon(iface[1]) == canon(port):
            vals = line.strip()[iface.end() :].replace("++", " ").replace("--", " ").split()
            if len(vals) == 5 and all(re.fullmatch(NUM, x) for x in vals):
                data[axis] = float(vals[0])
                if axis.endswith("_dbm"):
                    data[axis[:2] + "_low_dbm"] = float(vals[-1])
                    data[axis[:2] + "_high_dbm"] = float(vals[1])
    if "rx_dbm" not in data and "tx_dbm" not in data:
        return {}
    for direction in ("rx", "tx"):
        power, low, high = (data.get(direction + x) for x in ("_dbm", "_low_dbm", "_high_dbm"))
        state = "unknown"
        if power is not None and not (low is not None and high is not None and low >= high):
            if low is not None and power < low:
                state = "low"
            elif high is not None and power > high:
                state = "high"
            elif low is not None and high is not None:
                state = "within"
        data[direction + "_alarm"] = state
    return data


def events(raw, port):
    hits = []
    for n, line in enumerate(raw.splitlines(), 1):
        match = IFACE.search(line)
        if port and (not match or canon(match[1]) != canon(port)):
            continue
        ts = TIME.search(line)
        for key, pattern in (
            ("flap", "flap"),
            ("down", r"\bdown\b"),
            ("up", r"\bup\b"),
            ("crc", r"\bCRC\b"),
            ("stp", "topology change|STP/|SPANTREE"),
            ("optic", "transceiver|optical"),
            ("power", "power fail"),
            ("reboot", "reboot|restarted"),
        ):
            if re.search(pattern, line, re.I) and (
                match or key not in ("down", "up", "flap", "crc")
            ):
                hits.append(
                    dict(
                        line=n,
                        kind=key,
                        port=match[1] if match else None,
                        device_time=ts[0].strip() if ts else None,
                    )
                )
                break
    return {"events": hits[:32], "matches": len(hits)} if hits else {}


def basic(k, raw):
    data = {}
    if k == "version":
        patterns = dict(
            version=r"\bversion\s+([A-Za-z0-9._()-]{1,40})",
            model=r"(?:model number\s*:\s*|(?:Cisco|H3C|HUAWEI|Ruijie)\s+)([A-Z]+[-0-9][\w.-]{1,35})",
            uptime=r"uptime(?: is)?\s+((?:\d+ (?:years?|weeks?|days?|hours?|minutes?|seconds?)[, ]*)+)",
        )
        for key, pat in patterns.items():
            if m := re.search(pat, raw, re.I):
                data[key] = m[1][:100]
    elif k in ("cpu", "ram"):
        token = "cpu|usage|utilization" if k == "cpu" else "memory|usage|utilization|used"
        if m := re.search(rf"(?im)(?:{token})[^\n%]{{0,90}}?\b(\d{{1,3}}(?:\.\d+)?)\s*%", raw):
            if float(m[1]) <= 100:
                data["usage_pct"] = float(m[1])
        elif k == "ram":
            m = re.search(r"Total:\s*(\d{1,20}),?\s*Used:\s*(\d{1,20})\b", raw, re.I) or re.search(
                r"(?im)^Mem:\s*(\d{1,20})\s+(\d{1,20})\b", raw
            )
            if m and 0 < int(m[1]) and int(m[2]) <= int(m[1]):
                data["usage_pct"] = round(int(m[2]) / int(m[1]) * 100, 2)
    elif k in ("fans", "thermal", "supply"):
        entries = []
        for line in raw.splitlines():
            m = re.search(
                r"\b(not present|absent|normal|ok|good|faulty|failed|failure|abnormal|critical|warning|fault)\b",
                line,
                re.I,
            )
            if m:
                part = re.search(r"\b(fan|power|PSU|temperature|temp)\s*#?(\d{0,3})", line, re.I)
                entries.append(dict(component=part[0].strip() if part else k, status=m[1].lower()))
            if temp := re.search(
                r"(?i)(?:temperature|temp)\b[^0-9\n]{0,36}(-?\d{1,3})(?:\s*(?:°?C|degrees))", line
            ):
                data["temperature_c"] = int(temp[1])
        if entries:
            data["sensors"] = entries[:24]
    elif k in ("vlan_table", "trunks", "tree", "bundle"):
        entries = []
        for line in raw.splitlines():
            fields = {}
            if (
                k == "vlan_table"
                and (m := re.match(r"^\s*(?:VLAN\s+)?(\d{1,4})\s+", line, re.I))
                and 0 < int(m[1]) <= 4094
            ):
                fields["vlan"] = int(m[1])
            if k == "bundle" and (
                m := re.search(
                    r"\b((?:Po|Eth-Trunk|BAGG|Bridge-Aggregation|Ag|AggregatePort)\s*\d{1,5})(?:\(([A-Za-z]+)\))?",
                    line,
                    re.I,
                )
            ):
                fields.update(group=m[1], flags=m[2])
            if n := re.search(r"(?i)\bPVID\s*[: ]\s*(\d{1,4})", line):
                fields["pvid"] = int(n[1])
            tokens = re.findall(
                r"\b(?:down|up|lacp|active|inactive|static|dynamic|selected|unselected|forwarding|discarding|blocking|fwd|blk|desg|altn|root|trunk|access|hybrid|trunking|tagged|untagged)\b",
                line,
                re.I,
            )
            links = IFACE.findall(line)
            if links:
                fields["ports"] = links[:12]
            if tokens and (links or fields or k == "bundle"):
                fields["flags_text"] = tokens[:6]
            if links and k == "trunks":
                if m := re.search(r"(?i)\b(?:trunk|access|hybrid|trunking)\s+(\d{1,4})\b", line):
                    fields["pvid"] = int(m[1])
                if m := re.search(r"\s(\d+(?:[-,]\d+)+)\s*$", line):
                    fields["vlan_ranges"] = m[1][:128]
            if fields:
                entries.append(fields)
        if entries:
            data = {"rows": entries[:64], "omitted": max(0, len(entries) - 64)}
    return data


def parse(k, raw, port, ms=0):
    item = dict(ms=ms, state="unparsed")
    if any(len(line) > 1024 for line in raw.splitlines()):
        return dict(item, state="truncated")
    if not raw.strip():
        return dict(item, state="empty")
    if re.search(ERROR, raw):
        return dict(item, state="unsupported")
    if k == "ports":
        data = ports(raw)
    elif k in ("detail", "repeat"):
        data = detail(raw, port)
    elif k == "dom":
        data = optical(raw, port)
    elif k == "buffer":
        data = events(raw, port)
    else:
        data = basic(k, raw)
    if data:
        item.update(
            state="truncated" if data.get("omitted") or data.get("matches", 0) > 32 else "ok",
            data=data,
        )
    return item


def analyse(q, checks, times):
    def get(k):
        return checks.get(k, {}).get("data", {})

    flags = []
    delta = {}
    if "repeat" in checks:
        a, b = get("detail"), get("repeat")
        keys = [k for k in COUNTERS if k in a and k in b]
        elapsed = round(times["repeat"] - times["detail"], 3)
        if not keys or elapsed <= 0:
            delta = {"state": "unavailable"}
        elif any(b[k] < a[k] for k in keys) or a.get("cleared") != b.get("cleared"):
            delta = {"state": "reset_or_wrap"}
        else:
            delta = {
                "state": "measured",
                "seconds": elapsed,
                "increments": {k: b[k] - a[k] for k in keys},
            }
            for k, v in delta["increments"].items():
                if k.endswith("_bytes"):
                    rate = round(8 * v / elapsed)
                    delta[k[:2] + "_bps"] = rate
                    speed = b.get("speed_mbps")
                    if speed and a.get("speed_mbps") == speed:
                        delta[k[:2] + "_pct"] = round(100 * rate / (speed * 1e6), 2)
                elif v > 0 and k != "broadcasts":
                    flags.append(k + "_growing")
    dom = get("dom")
    for direction in ("rx", "tx"):
        state = dom.get(direction + "_alarm")
        if state in ("low", "high"):
            flags.append(direction + "_" + state)
    for k in ("fans", "supply", "thermal"):
        if any(
            item["status"] in ("fault", "failed", "failure", "critical", "abnormal", "faulty")
            for item in get(k).get("sensors", [])
        ):
            flags.append(k + "_fault")
    table = get("ports").get("ports", [])
    if any(x["state"] == "fault" for x in table):
        flags.append("port_fault")
    target = q["port"]
    if target:
        for entry in table:
            if canon(entry["port"]) == canon(target):
                entry["selected"] = True
    observed = get("buffer").get("events", [])
    relevant = [e for e in observed if not target or canon(e["port"]) == canon(target)]
    summary = dict(
        port=target,
        findings=flags,
        delta=delta,
        optical=dom,
        events=relevant,
        ports=table,
        source_order="device",
        attribution="unknown",
        historical_match=bool(relevant),
    )
    for k in (
        "cpu",
        "ram",
        "thermal",
        "fans",
        "supply",
        "version",
        "detail",
        "vlan_table",
        "trunks",
        "tree",
        "bundle",
    ):
        if get(k):
            summary[k] = get(k)
    states = [v["state"] for v in checks.values()]
    status = (
        "ok"
        if all(x == "ok" for x in states)
        else "partial"
        if any(get(k) for k in checks)
        else "insufficient"
    )
    if delta and delta["state"] != "measured" and status == "ok":
        status = "partial"
    if q["tool"] == "incident" and not relevant:
        status = "insufficient"
    return dict(status=status, checks=checks, evidence=summary)
