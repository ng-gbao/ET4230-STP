#!/usr/bin/env python3
"""Regenerate Figures 5.6, 5.7, 5.8 and 5.11 of the ET4230 STP v4 report.

All values are read from the committed evidence of the ET4230-STP repository
(revision 59310c74f608c5759b1deaf3bdf620b95a8ba816); nothing is hardcoded.

Inputs (relative to the repository root):
  python-simu/output/summary.csv      Python simulated convergence (convergence_ms)
  mininet-ovs/output/ovs-summary.csv  OVS sampled convergence per run
  mininet-ovs/output/ovs-timeline.csv OVS per-port state samples
  mininet-ovs/output/stp.pcap         BPDUs captured on s1-eth2

Outputs (PNG, 220 dpi):
  figure_5_6.png   Figure 5.6  OVS mean ± sample SD (n-1) and individual runs
  figure_5_7.png    Figure 5.7  Port-state timeline, run-1
  figure_5_8.png        Figure 5.8  BPDU distribution by type and flags
  figure_5_11.png  Figure 5.11 Python vs OVS mean convergence

Usage:
  pip install matplotlib numpy
  python report-figures/generate_figures.py
"""
import argparse
import csv
import statistics as st
import struct
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
B, G, L, GR = "#1F3864", "#7F7F7F", "#D6DCE5", "#2E7D32"
CASES = ["normal", "priority_change", "link_failure"]

# Figure 5.7: every bar's last state segment is drawn for this many seconds
# after the final sample of that port. This is a VISUAL EXTENSION only, so the
# final state is visible; it is not measured data (stated in the caption).
FINAL_SEGMENT_VISUAL_EXTENSION_S = 3.0
TIMELINE_RUN = "run-1"
TIMELINE_PORTS = [("normal", "s2-eth1"), ("normal", "s3-eth3"),
                  ("priority_change", "s4-eth2"), ("link_failure", "s4-eth2"),
                  ("link_failure", "s3-eth2")]
STATE_COLORS = {"blocking": "#7F7F7F", "listening": "#F2C14E", "learning": "#5B9BD5",
                "forwarding": GR, "disabled": "#B03A2E"}


def comma(v):
    return f"{v:.3f}".replace(".", ",")


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ovs_runs(repo):
    rows = read_csv(repo / "mininet-ovs/output/ovs-summary.csv")
    return {c: [float(r["sampled_seconds"]) for r in rows if r["case"] == c] for c in CASES}


def python_convergence(repo):
    rows = read_csv(repo / "python-simu/output/summary.csv")
    return {r["experiment"]: int(r["convergence_ms"]) / 1000 for r in rows}


def fig_ovs_stats(repo, out):
    vals = ovs_runs(repo)
    x = np.arange(len(CASES))
    m = [st.mean(vals[c]) for c in CASES]
    sd = [st.stdev(vals[c]) for c in CASES]  # sample SD, n-1
    fig, ax = plt.subplots(figsize=(6.2, 3.4))
    ax.bar(x, m, 0.5, yerr=sd, capsize=6, color=L, edgecolor=B,
           label=f"OVS: trung bình ± SD mẫu (n = {len(vals[CASES[0]])})")
    for i, c in enumerate(CASES):
        ax.scatter([i] * len(vals[c]), vals[c], color=B, s=18, zorder=3,
                   label="OVS: từng lần chạy" if i == 0 else None)
        ax.text(i, m[i] + sd[i] + 1.5, comma(m[i]), ha="center", fontsize=9, weight="bold")
    ax.set_xticks(x, CASES)
    ax.set_ylabel("Thời gian hội tụ lấy mẫu (s)")
    ax.set_ylim(0, 62)
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "figure_5_6.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def fig_timeline(repo, out):
    tl = read_csv(repo / "mininet-ovs/output/ovs-timeline.csv")
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    for k, (case, port) in enumerate(TIMELINE_PORTS):
        s = sorted((float(r["elapsed_seconds"]), r["state"]) for r in tl
                   if r["run"] == TIMELINE_RUN and r["case"] == case
                   and r["interface"] == port and r["phase"] == "case")
        if not s:
            raise SystemExit(f"no samples for {TIMELINE_RUN} {case} {port}")
        end = s[-1][0] + FINAL_SEGMENT_VISUAL_EXTENSION_S
        for (t0, state), (t1, _) in zip(s, s[1:] + [(end, None)]):
            ax.barh(k, t1 - t0, left=t0, color=STATE_COLORS.get(state, "white"),
                    edgecolor="none", height=0.55)
    ax.set_yticks(range(len(TIMELINE_PORTS)), [f"{c} · {p}" for c, p in TIMELINE_PORTS], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel(f"Thời gian kể từ trigger (s), {TIMELINE_RUN}, mẫu OVSDB ~1 s")
    ax.set_xlim(0, 60)
    ax.legend(handles=[Patch(color=v, label=k) for k, v in STATE_COLORS.items() if k != "disabled"],
              fontsize=7.5, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "figure_5_7.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def bpdu_counts(pcap):
    """Count BPDUs from a little-endian classic PCAP of Ethernet/802.3+LLC frames.

    BPDU starts after 14-byte Ethernet header + 3-byte LLC (offset 17):
    [0:2] protocol id, [2] version, [3] type (0x00 Config, 0x80 TCN), [4] flags.
    """
    data = Path(pcap).read_bytes()
    if struct.unpack("<I", data[:4])[0] != 0xA1B2C3D4:
        raise SystemExit("unsupported PCAP format (expected little-endian microsecond PCAP)")
    counts = {"flags00": 0, "tc": 0, "tc_tca": 0, "tcn": 0}
    off = 24
    while off < len(data):
        incl = struct.unpack("<I", data[off + 8:off + 12])[0]
        bpdu = data[off + 16 + 17:off + 16 + incl]
        off += 16 + incl
        if bpdu[3] == 0x80:
            counts["tcn"] += 1
        elif bpdu[3] == 0x00:
            counts[{0x00: "flags00", 0x01: "tc", 0x81: "tc_tca"}[bpdu[4]]] += 1
    return counts


def fig_bpdu(repo, out):
    c = bpdu_counts(repo / "mininet-ovs/output/stp.pcap")
    labels = ["Config\nflags 0x00", "Config\nTC (0x01)", "Config\nTC+TCA (0x81)", "TCN\n(0x80)"]
    cnt = [c["flags00"], c["tc"], c["tc_tca"], c["tcn"]]
    fig, ax = plt.subplots(figsize=(5.6, 3))
    bars = ax.bar(labels, cnt, color=[L, L, L, G], edgecolor=B, width=0.55)
    for r, v in zip(bars, cnt):
        ax.text(r.get_x() + r.get_width() / 2, v + 1.5, str(v), ha="center", weight="bold")
    ax.set_ylabel("Số frame")
    ax.set_ylim(0, 92)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "figure_5_8.png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    return cnt


def fig_py_vs_ovs(repo, out):
    vals, py = ovs_runs(repo), python_convergence(repo)
    x, w = np.arange(len(CASES)), 0.36
    m = [st.mean(vals[c]) for c in CASES]
    fig, ax = plt.subplots(figsize=(6.2, 3.4))
    ax.bar(x - w / 2, [py[c] for c in CASES], w, color=G, label="Python (thời gian mô phỏng)")
    ax.bar(x + w / 2, m, w, color=B, label="OVS trung bình (wall-clock lấy mẫu)")
    for i, c in enumerate(CASES):
        ax.text(i - w / 2, py[c] + 1, comma(py[c]), ha="center", fontsize=8)
        ax.text(i + w / 2, m[i] + 1, comma(m[i]), ha="center", fontsize=8)
    ax.set_xticks(x, CASES)
    ax.set_ylabel("Giây")
    ax.set_ylim(0, 62)
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "figure_5_11.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def main():
    here = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", type=Path, default=here.parent, help="ET4230-STP repository root (default: parent of report-figures)")
    p.add_argument("--out", type=Path, default=here / "output", help="output directory (default: report-figures/output)")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    fig_ovs_stats(a.repo, a.out)
    fig_timeline(a.repo, a.out)
    cnt = fig_bpdu(a.repo, a.out)
    fig_py_vs_ovs(a.repo, a.out)
    print(f"Wrote 4 figures to {a.out}; BPDU counts (0x00, TC, TC+TCA, TCN) = {cnt}")


if __name__ == "__main__":
    main()
