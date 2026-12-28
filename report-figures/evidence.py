"""Read the committed evidence used by the report figures (standard library only).

Primary data:       python-simu/output/, mininet-ovs/output/
Supplementary data: stp-timer-investigation/ (timer diagnostic, Figure 5.7a only)

The two OVS datasets are never merged. Every function reads files and derives
values; no experimental result is stored here.
"""
import csv
import json
import re
import struct
from datetime import datetime, timezone
from pathlib import Path

PRIMARY_OVS = Path("mininet-ovs/output")
PYTHON_OUTPUT = Path("python-simu/output")
DIAGNOSTIC = Path("stp-timer-investigation")
OVS_CASES = ["normal", "priority_change", "link_failure"]

# The simulator and OVS call a blocked port "alternate". Classic STP has no such
# formal role, so the report uses N (non-designated) for presentation.
REPORT_ROLE = {"root": "R", "designated": "D", "alternate": "N", "disabled": "X"}

EXPIRY = re.compile(r"^(\S+Z)\|\d+\|stp\|DBG\|bridge: (\S+), port: (\S+), message age timer expired$")


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# Python simulator -----------------------------------------------------------

def python_convergence(repo):
    """Simulated convergence in seconds, by scenario."""
    return {row["experiment"]: int(row["convergence_ms"]) / 1000
            for row in read_csv(repo / PYTHON_OUTPUT / "summary.csv")}


def scenario_change(case):
    """Describe what a scenario of the shared configuration changes."""
    if "priority" in case:
        return "{} priority {}".format(*case["priority"])
    if "fail_link" in case:
        return f"{case['fail_link'].replace('-', '–')} down"
    if "path_costs" in case:
        return ", ".join(f"{link.replace('-', '–')} cost {cost}" for link, cost in case["path_costs"].items())
    if "timers" in case:
        return ", ".join(f"{name.replace('_', ' ').title()} {ms / 1000:g} s" for name, ms in case["timers"].items())
    return "initial startup"


def python_topologies(repo):
    """Settled topology per scenario, joined from the configuration and results.

    A link is "forwarding" only if both endpoints forward, "failed" if an
    endpoint is disabled and "blocked" otherwise.
    """
    config = read_json(repo / "experiments/five_switch.json")
    results = {row["experiment"]: row for row in read_json(repo / PYTHON_OUTPUT / "summary.json")}
    ports = {(row["experiment"], row["bridge"], int(row["port"])): (row["role"], row["state"])
             for row in read_csv(repo / PYTHON_OUTPUT / "ports.csv")}
    topologies = []
    for case in config["experiments"]:
        name = case["name"]
        result = results[name]
        links = []
        for link, a, a_port, b, b_port, _ in config["links"]:
            ends = [(bridge, port, *ports[name, bridge, port]) for bridge, port in ((a, a_port), (b, b_port))]
            states = [end[3] for end in ends]
            kind = ("forwarding" if states == ["forwarding"] * 2
                    else "failed" if "disabled" in states else "blocked")
            links.append({"name": link, "ends": ends, "kind": kind})
        tree = [link["name"] for link in links if link["kind"] == "forwarding"]
        if tree != result["forwarding_links"]:
            raise ValueError(f"{name}: ports.csv and summary.json disagree on the forwarding tree")
        roots = [bridge for bridge, data in result["bridges"].items()
                 if result["root_id"].endswith(config["bridges"][bridge]["mac"])]
        topologies.append({"name": name, "change": scenario_change(case), "root": roots[0], "links": links,
                           "costs": {bridge: data["root_cost"] for bridge, data in result["bridges"].items()}})
    return topologies


def python_port_states(repo, case, interface):
    """Return [(seconds, state)] for one port relative to the scenario trigger.

    For scenarios applied to a settled network the first entry is the state
    recorded before the trigger, given as (None, state).
    """
    bridge, port = interface.split("-eth")
    result = next(row for row in read_json(repo / PYTHON_OUTPUT / "summary.json") if row["experiment"] == case)
    states = []
    if result["before"]:
        states.append((None, next(p["state"] for p in result["before"]["ports"]
                                  if p["bridge"] == bridge and p["port"] == int(port))))
    states += [(int(row["elapsed_ms"]) / 1000, row["state"])
               for row in read_csv(repo / PYTHON_OUTPUT / "timeline.csv")
               if (row["experiment"], row["kind"], row["bridge"], row["port"]) == (case, "port_state", bridge, port)]
    return states


def python_observed_seconds(repo, case):
    """Length of the recorded observation after the trigger."""
    row = next(r for r in read_csv(repo / PYTHON_OUTPUT / "summary.csv") if r["experiment"] == case)
    return (int(row["observed_until_ms"]) - int(row["trigger_ms"])) / 1000


# Open vSwitch ---------------------------------------------------------------

def ovs_runs(repo):
    """Sampled convergence of the primary repetitions, by scenario."""
    rows = read_csv(repo / PRIMARY_OVS / "ovs-summary.csv")
    return {case: [float(r["sampled_seconds"]) for r in rows if r["case"] == case] for case in OVS_CASES}


def ovs_samples(repo, run, case, interface):
    """Primary samples [(seconds, state)] of one port after the trigger."""
    samples = sorted((float(r["elapsed_seconds"]), r["state"])
                     for r in read_csv(repo / PRIMARY_OVS / "ovs-timeline.csv")
                     if (r["run"], r["case"], r["phase"], r["interface"]) == (run, case, "case", interface))
    if not samples:
        raise ValueError(f"no samples for {run} {case} {interface}")
    return samples


def segments(samples):
    """Merge equal consecutive samples into [(start, end, value)].

    A segment starts at the first sample showing its value and ends at the first
    sample showing the next one. The last segment ends at the last sample.
    """
    merged = []
    for time, value in samples:
        if not merged or merged[-1][1] != value:
            merged.append((time, value))
    ends = [start for start, _ in merged[1:]] + [samples[-1][0]]
    return [(start, end, value) for (start, value), end in zip(merged, ends)]


def bpdu_counts(pcap):
    """Count BPDUs in a little-endian classic PCAP of 802.3 + LLC frames.

    The BPDU starts after the 14-byte Ethernet and 3-byte LLC headers. Byte 3 is
    the type (0x00 Configuration, 0x80 TCN); byte 4 holds the Configuration flags.
    """
    data = Path(pcap).read_bytes()
    if struct.unpack("<I", data[:4])[0] != 0xA1B2C3D4:
        raise ValueError("unsupported PCAP format (expected little-endian microsecond PCAP)")
    counts = {"flags00": 0, "tc": 0, "tc_tca": 0, "tcn": 0}
    offset = 24
    while offset < len(data):
        length = struct.unpack("<I", data[offset + 8:offset + 12])[0]
        bpdu = data[offset + 16 + 17:offset + 16 + length]
        offset += 16 + length
        if bpdu[3] == 0x80:
            counts["tcn"] += 1
        elif bpdu[3] == 0x00:
            counts[{0x00: "flags00", 0x01: "tc", 0x81: "tc_tca"}[bpdu[4]]] += 1
        else:
            raise ValueError(f"unexpected BPDU type {bpdu[3]:#04x}")
    return counts


# Supplementary timer diagnostic ----------------------------------------------

def message_age_expirations(log):
    """Return [(epoch seconds, bridge, interface)] logged by the OVS stp module."""
    events = []
    for line in Path(log).read_text(encoding="utf-8").splitlines():
        match = EXPIRY.match(line)
        if match:
            stamp = datetime.strptime(match[1], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
            events.append((stamp.timestamp(), match[2], match[3]))
    return events


def expirations_in_phase(events, phase):
    """Select expirations logged during one phase, relative to its start.

    A baseline and the scenario that follows it have separate start timestamps,
    so startup expirations are never attributed to the scenario.
    """
    start = phase["started_epoch_s"]
    end = start + phase["samples"][-1]["elapsed_s"]
    return [(epoch - start, bridge, port) for epoch, bridge, port in events if start <= epoch <= end]


def link_failure_diagnostic(repo, source, old_root="s4-eth1", new_root="s4-eth2"):
    """Relate the logged timer expiration to the sampled ports in one trial."""
    trial = next(t for t in read_json(repo / DIAGNOSTIC / "results" / source) if t["experiment"] == "link_failure")
    expired = [t for t, _, port in expirations_in_phase(
        message_age_expirations(repo / DIAGNOSTIC / "stp-debug.log"), trial) if port == old_root]
    if len(expired) != 1:
        raise ValueError(f"{source}: expected one {old_root} expiration after the failure, found {len(expired)}")
    ports = {port: [(s["elapsed_s"], (s["ports"][port]["stp_role"], s["ports"][port]["stp_state"]))
                    for s in trial["samples"]] for port in (old_root, new_root)}
    first = {}
    for time, (role, state) in ports[new_root]:
        if role == "root":
            first.setdefault(state, time)
    return {"expired": expired[0], "ports": ports, "old_root": old_root, "new_root": new_root,
            "first": first, "gap": first["listening"] - expired[0],
            "convergence": trial["sampled_convergence_seconds"]}
