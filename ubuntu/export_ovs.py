"""Summarize complete OVS repetitions. The capture run is kept separate."""
import csv
import json
import statistics
import sys
from pathlib import Path


def export(folder):
    rows, ports, timeline = [], [], []
    for path in sorted(folder.glob("run-*.json")):
        trials = json.loads(path.read_text())
        if [trial["experiment"] for trial in trials] != ["normal", "priority_change", "link_failure"]:
            raise ValueError(f"incomplete trial: {path}")
        for trial in trials:
            key = [path.stem, trial["experiment"]]
            rows.append(key + [trial["root_id"], trial["sampled_convergence_seconds"],
                               trial["ping_loss_percent"], " ".join(trial["forwarding_links"])])
            for name, data in trial["ports"].items():
                ports.append(key + [name, data["role"], data["state"]])
            for phase in (["baseline", "case"] if "baseline" in trial else ["case"]):
                for sample in trial.get(phase, trial)["samples"]:
                    for name, data in sample["ports"].items():
                        timeline.append(key + [phase, sample["elapsed_s"], sample["matched"], name,
                                               data.get("stp_role"), data.get("stp_state")])
    if not rows:
        raise ValueError("no complete trials")
    stats = []
    for case in sorted({r[1] for r in rows}):
        values = [r[3] for r in rows if r[1] == case]
        stats.append([case, len(values), min(values), statistics.mean(values), max(values),
                      statistics.stdev(values) if len(values) > 1 else None])
    for name, header, body in [
        ("summary", "run case root sampled_seconds loss_percent edges", rows),
        ("ports", "run case interface role state", ports),
        ("timeline", "run case phase elapsed_seconds matched interface raw_role state", timeline),
        ("statistics", "case n min_s mean_s max_s sample_sd_s", stats),
    ]:
        with (folder / f"ovs-{name}.csv").open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header.split())
            writer.writerows(body)


if __name__ == "__main__":
    export(Path(sys.argv[1]))
