"""Opt-in, bounded, single-operator evidence handoff across sequential sessions."""

import json
import os
import re
from datetime import datetime, timezone

from .settings import NAME, matches


def linux_links(raw):
    links = []
    for section in re.split(r"(?m)^\d+: ", raw)[1:]:
        port = section.split(":", 1)[0].split("@")[0]
        if not matches(NAME, port) or port == "lo":
            continue
        values = {}
        for direction, errors, drops in re.findall(
            r"(?m)^\s*(RX|TX):\s*bytes\s+packets\s+errors\s+dropped[^\n]*\n\s*\d+\s+\d+\s+(\d{1,20})\s+(\d{1,20})",
            section,
        ):
            values[direction.lower() + "_errors"] = int(errors)
            values[direction.lower() + "_drops"] = int(drops)
        if values:
            links.append(dict(port=port, **values))
    return links[:16]


def summary(result, vendor):
    if vendor:
        ev = result.get("evidence", {})
        if not ev.get("port"):
            return []
        dom = ev["optical"]
        data = dict(port=ev["port"])
        if "crc" in ev["delta"].get("increments", {}):
            data.update(crc_delta=ev["delta"]["increments"]["crc"], seconds=ev["delta"]["seconds"])
        for key in ("rx_dbm", "rx_low_dbm", "tx_dbm"):
            if key in dom:
                data[key] = dom[key]
        return [data] if len(data) > 1 else []
    return linux_links(result.get("checks", {}).get("interfaces", {}).get("data", ""))


def valid(row):
    from .switches import PORT, VENDORS

    if not isinstance(row, dict) or set(row) != {"node", "device", "utc", "mode", "links"}:
        return False
    if (
        row["mode"] not in ("demo", "ssh")
        or row["device"] not in ("linux", *VENDORS)
        or not matches(NAME, row["node"])
    ):
        return False
    if not matches(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}\+00:00", row["utc"]):
        return False
    if not isinstance(row["links"], list) or not 1 <= len(row["links"]) <= 16:
        return False
    for link in row["links"]:
        if not isinstance(link, dict) or not matches(
            NAME if row["device"] == "linux" else "(?ai)" + PORT, link.get("port")
        ):
            return False
        if link.keys() - {
            "port",
            "rx_errors",
            "rx_drops",
            "tx_errors",
            "tx_drops",
            "crc_delta",
            "seconds",
            "rx_dbm",
            "tx_dbm",
            "rx_low_dbm",
        }:
            return False
        if any(
            type(v) not in (int, float) or not -1000 <= v < 10**22
            for k, v in link.items()
            if k != "port"
        ):
            return False
    return True


def exchange(path, result, vendor, utc):
    # No generic persistence of model data, device logs, credentials or addresses.
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_size > 65536)):
        raise ValueError
    rows = []
    if path.exists():
        with path.open("rb") as f:
            for line in f.read(65537).splitlines():
                entry = json.loads(line)
                if not valid(entry) or entry["mode"] != result["mode"]:
                    raise ValueError
                rows.append(entry)
    now = datetime.now(timezone.utc)
    prior = next(
        (
            r
            for r in reversed(rows)
            if (r["device"] == "linux") == bool(vendor)
            and 0 <= (now - datetime.fromisoformat(r["utc"])).total_seconds() < 86400
        ),
        None,
    )
    links = summary(result, vendor)
    if links:
        entry = dict(
            node=result["node"], device=vendor or "linux", utc=utc, mode=result["mode"], links=links
        )
        if not valid(entry):
            raise ValueError
        line = json.dumps(entry, separators=(",", ":")) + "\n"
        if path.exists() and path.stat().st_size + len(line) > 65536:
            raise ValueError
        with open(
            path,
            "a",
            encoding="ascii",
            newline="\n",
            opener=lambda p, f: os.open(p, f | getattr(os, "O_NOFOLLOW", 0), 0o600),
        ) as stream:
            stream.write(line)
    return dict(saved=bool(links), previous=prior, relationship="unverified")
