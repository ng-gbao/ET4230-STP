"""Run all five-switch scenarios and export data, charts and a log."""

import argparse
import hashlib
import subprocess
import sys
import xml.etree.ElementTree as ET
import csv
from dataclasses import asdict
from itertools import groupby
import json
from pathlib import Path

from simulator import Simulation, Timers, connected_components
from visualize import render


def stable(sim, snapshot):
    counts = snapshot["state_counts"]
    return (snapshot["connected"] and snapshot["loop_free"]
            and not (counts["listening"] or counts["learning"])
            and sim.now - sim.last_change >= sim.timers.max_age)


def connectivity_restoration(bridges, links, timeline, before, trigger):
    """Measure the final uninterrupted connected interval at event timestamps."""
    forwarding = {(port["bridge"], port["port"]) for port in before["ports"]
                  if port["state"] == "forwarding"} if before else set()
    connected = before["connected"] if before else len(bridges) == 1
    since = trigger if connected else None
    state_changes = (change for change in timeline if change["kind"] == "port_state")
    for timestamp, changes in groupby(state_changes, key=lambda change: change["time_ms"]):
        for change in changes:
            port = (change["bridge"], change["port"])
            if change["state"] == "forwarding":
                forwarding.add(port)
            else:
                forwarding.discard(port)
        edges = ((a, b) for _, a, ap, b, bp, _ in links
                 if (a, ap) in forwarding and (b, bp) in forwarding)
        if len(connected_components(bridges, edges)) != 1:
            since = None
        elif since is None:
            since = timestamp
    return None if since is None else since - trigger


def run(config):
    duration = config["phase_ms"]
    results = []
    for case in config["experiments"]:
        timers = Timers(**(config.get("timers", {}) | case.get("timers", {})))
        if duration < timers.max_age:
            raise ValueError("phase must accommodate the stability observation window")
        cost_overrides = case.get("path_costs", {})
        links = [
            (*row[:-1], cost_overrides.get(row[0], row[-1])) for row in config["links"]
        ]
        if cost_overrides.keys() - {row[0] for row in links}:
            raise ValueError(f"{case['name']}: path cost override names an unknown link")
        sim = Simulation(config["bridges"], links, config["propagation_ms"], timers=timers)
        trigger = 0
        first_change = 0
        before = None
        baseline_convergence_ms = None
        if "priority" in case or "fail_link" in case:
            sim.run(duration)
            before = sim.snapshot()
            if not stable(sim, before):
                raise RuntimeError(f"{case['name']}: baseline did not stabilize")
            baseline_convergence_ms = sim.last_change
            trigger = duration
            first_change = len(sim.changes)
            if "priority" in case:
                sim.set_priority(*case["priority"])
            if "fail_link" in case:
                sim.set_link(case["fail_link"], False)

        sim.run(trigger + duration)
        snapshot = sim.snapshot()
        root = snapshot["bridges"][case["expect_root"]]["bridge_id"]
        counts = snapshot["state_counts"]
        if (
            {b["root_id"] for b in snapshot["bridges"].values()} != {root}
            or not stable(sim, snapshot)
            or [counts[s] for s in ("forwarding", "blocking", "disabled")] != case["expect_counts"]
        ):
            raise RuntimeError(f"{case['name']}: unexpected or unstable outcome: {snapshot}")

        timeline = sim.changes[first_change:]
        control_ms = 0
        port_state_ms = 0
        for change in timeline:
            elapsed = change["time_ms"] - trigger
            if change["kind"] == "port_state":
                port_state_ms = elapsed
            elif change["kind"] != "link":
                control_ms = elapsed
        results.append({
            "experiment": case["name"],
            "phase": "reconvergence" if before is not None else "startup",
            "root_id": root,
            "time_basis": "simulated",
            "trigger_ms": trigger,
            "observed_until_ms": sim.now,
            "stability_window_ms": timers.max_age,
            "baseline_convergence_ms": baseline_convergence_ms,
            "control_convergence_ms": control_ms,
            "port_state_convergence_ms": port_state_ms,
            "convergence_ms": max(control_ms, port_state_ms),
            "connectivity_restoration_ms": connectivity_restoration(
                sim.bridges, links, timeline, before, trigger),
            "timers_ms": asdict(timers),
            "propagation_ms": sim.propagation,
            "path_costs": {row[0]: row[-1] for row in links},
            "timeline": timeline,
            "before": before,
            **snapshot,
        })
    return results


def export(results, output):
    output.mkdir(parents=True, exist_ok=True)
    (output / "summary.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    with (output / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        fields = ("experiment", "phase", "root_id", "time_basis", "trigger_ms",
                  "observed_until_ms", "stability_window_ms",
                  "baseline_convergence_ms", "control_convergence_ms",
                  "port_state_convergence_ms", "convergence_ms", "connectivity_restoration_ms",
                  "forwarding", "blocking",
                  "disabled", "connected", "loop_free")
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        for result in results:
            writer.writerow({key: result.get(key, result["state_counts"].get(key)) for key in fields})

    with (output / "timeline.csv").open("w", newline="", encoding="utf-8") as stream:
        fields = sorted({k for row in results for event in row["timeline"] for k in event})
        writer = csv.DictWriter(stream, ["experiment", "elapsed_ms", *fields], lineterminator="\n")
        writer.writeheader()
        for row in results:
            for event in row["timeline"]:
                writer.writerow(dict(event, experiment=row["experiment"],
                                     elapsed_ms=event["time_ms"]-row["trigger_ms"]))

    with (output / "ports.csv").open("w", newline="", encoding="utf-8") as stream:
        fields = ("experiment", "bridge", "port", "peer", "peer_port", "role", "state")
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        for result in results:
            for port in result["ports"]:
                writer.writerow({"experiment": result["experiment"], **port})


LAB = Path(__file__).resolve().parent
ROOT = LAB.parent
CONFIG = ROOT / "experiments/five_switch.json"


def verify(output):
    """Run the test suite and record checksums for the published lab bundle."""
    report = output / "pytest.xml"
    subprocess.run([sys.executable, "-m", "pytest", "-q", f"--junitxml={report}"],
                   cwd=ROOT, check=True)
    xml = ET.parse(report)
    for suite in xml.iter("testsuite"):
        suite.attrib.pop("hostname", None)
    xml.write(report, encoding="utf-8", xml_declaration=True)
    files = [CONFIG, *sorted(LAB.glob("*.py")), report, output / "python.log",
             *(output / name for name in ("summary.json", "summary.csv", "ports.csv",
                                          "timeline.csv", "comparison.svg", "comparison.png",
                                          "trees.svg"))]
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}"
             for p in files]
    (output / "checksums.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=LAB / "output")
    parser.add_argument("--verify", action="store_true", help="run tests and checksum the default output")
    args = parser.parse_args()
    output = args.output.resolve()
    if args.verify and output != LAB / "output":
        parser.error("--verify requires the default output directory")
    results = run(json.loads(CONFIG.read_text(encoding="utf-8")))
    export(results, output)
    render(results, output)
    lines = [f"{r['experiment']}: {r['root_id']}, "
             f"convergence {r['convergence_ms']} ms simulated, "
             f"connectivity {r['connectivity_restoration_ms']} ms simulated, "
             f"{r['state_counts']}" for r in results]
    log = "\n".join(lines) + "\n"
    (output / "python.log").write_text(log, encoding="utf-8")
    print(log, end="")
    if args.verify:
        verify(output)


if __name__ == "__main__":
    main()
