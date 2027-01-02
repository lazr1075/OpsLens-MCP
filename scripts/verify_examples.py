"""Run from the checkout with python -m scripts.verify_examples. Synthetic inputs only."""

import json

from opslens_mcp import collector, demo, settings


def check_examples():
    comparison = demo.demo(settings.request("config_compare", demo.APP, include_changes=True))
    address = comparison["diff"]["SERVER_ADDRESS"]
    assert address["pairs"] == {
        "env_file_vs_service_env": "equal",
        "env_file_vs_runtime_env": "different",
        "service_env_vs_runtime_env": "different",
    }
    assert address["sources"]["env_file"]["port"] == 8008
    assert address["sources"]["service_env"]["port"] == 8008
    assert address["sources"]["runtime_env"] == {"state": "set", "port_status": "not_explicit"}
    assert "paused" in comparison["checks"]["deployment"]["data"]
    assert "hub.example.invalid" not in json.dumps(comparison)

    spec = settings.request("incident", demo.APP)
    incident = demo.demo(spec)
    evidence = incident["evidence"]
    errors = [e for e in evidence["events"] if e["kind"] == "yaml_type"]
    assert evidence["type_error_count"] == 2
    assert {(e["config_line"], e["actual"], e["expected"]) for e in errors} == {(31, "str", "int")}
    assert any(e["kind"] == "startup_failed" for e in evidence["events"])
    assert any(e["kind"] == "config_loaded" for e in evidence["events"])
    assert evidence["listening_now"] == [8008] and evidence["attribution"] == "unknown"

    # Present state is unchanged, but none of the incident logs is readable.
    def missing_logs(label, args):
        if label.startswith("history_") or label == "install_log":
            raise PermissionError
        return 0, demo.SAMPLES[label]

    limited = collector.collect(spec, missing_logs)
    assert limited["status"] == "insufficient"
    assert limited["checks"]["history_1"]["state"] == "denied"
    assert limited["checks"]["history_2"]["state"] == "denied"
    assert limited["checks"]["current_listeners"]["data"]["ports"] == [8008]
    assert not limited["evidence"]["events"]
    assert limited["evidence"]["attribution"] == "unknown"

    return {
        "mode": "synthetic",
        "configuration": address["sources"],
        "history": {
            "matched_type_errors": evidence["type_error_count"],
            "config_line": errors[0]["config_line"],
            "attribution": evidence["attribution"],
        },
        "missing_history": {
            "status": limited["status"],
            "ports_now": limited["checks"]["current_listeners"]["data"]["ports"],
            "attribution": limited["evidence"]["attribution"],
        },
    }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable checks.")
    print(json.dumps(check_examples(), indent=2))
