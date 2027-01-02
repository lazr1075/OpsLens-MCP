"""Synthetic traces go through the same projection as device responses."""

from .parse import analyse, parse


def sample(vendor, k):
    base = {"h3c": "1/0/", "huawei": "0/0/", "ruijie": "0/", "cisco": "1/0/"}[vendor]
    port = ("GE" if vendor in ("h3c", "huawei") else "Gi") + base
    ios = vendor in ("cisco", "ruijie")
    if k == "ports":

        def line(n):
            state = "down" if n in (3, 10, 12, 19) else "up"
            if ios:
                return f"{port}{n} {'connected' if state == 'up' else 'notconnect'} 20 full 1000"
            return f"{port}{n} {state} 1G full"

        return "\n".join(line(n) for n in range(1, 25))
    if k in ("detail", "repeat"):
        inc = int(k == "repeat")
        if vendor == "huawei":
            return f"""{port}8 current state : UP
 Speed : 1000, Duplex: FULL
 Input: {24000 + inc * 2000} packets, {19800000 + inc * 3000000} bytes
 Total Error: {12531 + inc * 58}, CRC: {12531 + inc * 58}
 Output: {12000 + inc * 600} packets, {4800000 + inc * 800000} bytes"""
        if vendor == "h3c":
            return f"""{port}8
 Current state: UP
 1000Mbps, full-duplex mode
 Input: {24000 + inc * 2000} packets, {19800000 + inc * 3000000} bytes
 {12531 + inc * 58} input errors, {12531 + inc * 58} CRC, 0 frame
 Output: {12000 + inc * 600} packets, {4800000 + inc * 800000} bytes
 0 output errors"""
        return f"""{port}8 is up, line protocol is up
 Full-duplex, 1000Mb/s
 24000 packets input, {19800000 + inc * 3000000} bytes
 {12531 + inc * 58} input errors, {12531 + inc * 58} CRC
 12000 packets output, {4800000 + inc * 800000} bytes
 0 output errors
 Total output drops: 0"""
    if k == "dom":
        if vendor == "huawei":
            return "Current RX Power(dBm): -23.6\nDefault RX Power Low Threshold(dBm): -20\nDefault RX Power High Threshold(dBm): 2\nCurrent TX Power(dBm): -3.2\nTemperature(C): 46"
        if vendor == "cisco":
            return f"Transmit Power (dBm)\n{port}8 -3.2 2 1 -8 -9\nReceive Power (dBm)\n{port}8 -23.6 -- 2 1 -19 -20"
        return """Temp(C) Voltage(V) Bias(mA) RX power(dBm) TX power(dBm)
 46 3.31 7.5 -23.6 -3.2
 Alarm thresholds:
 High 80 3.6 15 2 2
 Low -5 3.0 2 -20 -9"""
    return dict(
        version="Model number: S5800\nVersion 7.1.070\nuptime is 3 days, 2 hours",
        cpu="CPU utilization for five seconds: 23%",
        ram="Memory usage: 48%",
        fans="Fan 1 OK\nPower 1 OK\nTemperature: 46 Celsius",
        thermal="Temperature: 46 Celsius",
        supply="Power 1 normal",
        vlan_table=f"20 active {port}8",
        trunks=f"{port}8 trunk 20 20,30",
        tree=f"{port}8 DESG FWD",
        bundle=f"Po1(SU) LACP {port}1(P) {port}2(P)",
        buffer=f"2026-01-02 13:55:21 {port}8 changed state to down\n2026-01-02 13:55:24 {port}8 changed state to up",
    )[k]


def demo(q):
    checks = {k: parse(k, sample(q["vendor"], k), q["port"]) for k in q["commands"]}
    result = analyse(q, checks, {"detail": 0, "repeat": q["interval"]})
    result["synthetic"] = True
    return result
