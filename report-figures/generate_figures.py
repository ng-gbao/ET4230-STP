#!/usr/bin/env python3
"""Generate the seven data-driven figures of the ET4230 STP report.

All plotted values are read from committed evidence through evidence.py. The
script never runs the simulator, Mininet or Open vSwitch.

  Figure  Input (relative to the repository root)
  5.1     experiments/five_switch.json, python-simu/output/{summary.json,ports.csv}
  5.2     python-simu/output/{summary.json,summary.csv,timeline.csv}
  5.6     mininet-ovs/output/ovs-summary.csv
  5.7     mininet-ovs/output/ovs-timeline.csv
  5.7a    stp-timer-investigation/{stp-debug.log,results/run-1.json,results/capture.json}
  5.8     mininet-ovs/output/stp.pcap
  5.11    python-simu/output/summary.csv, mininet-ovs/output/ovs-summary.csv

Each figure is written as figure_<number>.png (300 dpi) and .svg.

Usage:
  python3 -m pip install "matplotlib>=3.6"
  python3 report-figures/generate_figures.py [--repo DIR] [--out DIR]
"""
import argparse
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

import evidence as ev

DPI = 300
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5, "legend.frameon": False,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#5F6368",
    "axes.axisbelow": True, "grid.color": "#E3E5E8", "grid.linewidth": 0.7, "hatch.linewidth": 0.5,
    "svg.hashsalt": "et4230-stp",
})
INK, MUTED = "#1A1A1A", "#5F6368"
NAVY, LIGHT = "#1F3864", "#A9C1DF"

# Shared by Figures 5.2, 5.7 and 5.7a: (fill, hatch, label ink). Hatching and
# in-band labels keep the states distinct in grayscale.
STATES = {
    "blocking": ("#9AA0A8", None, INK),
    "listening": ("#E3A21A", "////", INK),
    "learning": ("#4F9BDC", "....", INK),
    "forwarding": ("#1B7A43", None, "white"),
    "disabled": ("#FFFFFF", "xxxx", INK),
}
HATCH_INK = {"listening": "#A8700A", "learning": "#235F94", "disabled": "#8A2A22"}
SCENARIO = {"normal": "Normal", "priority_change": "Priority change", "link_failure": "Link failure",
            "blocked_link_failure": "Blocked link failure", "higher_path_cost": "Higher path cost",
            "short_forward_delay": "Short Forward Delay"}


def save(fig, out, name):
    # Fixed metadata keeps repeated runs comparable.
    fig.savefig(out / f"{name}.png", dpi=DPI, bbox_inches="tight", metadata={"Software": None})
    fig.savefig(out / f"{name}.svg", bbox_inches="tight", metadata={"Date": None})
    plt.close(fig)


def band(ax, y, start, end, state, height=0.62, label=True, min_label=4.5):
    """Draw one port-state interval, named inside the band when it fits."""
    fill, hatch, ink = STATES[state]
    ax.barh(y, end - start, left=start, height=height, color=fill, hatch=hatch,
            edgecolor=HATCH_INK.get(state, fill), linewidth=0.6 if state == "disabled" else 0)
    ax.plot([start, start], [y - height / 2, y + height / 2], color="white", linewidth=1.2)
    if label and end - start >= min_label:
        ax.text((start + end) / 2, y, state.capitalize(), ha="center", va="center", fontsize=8, color=ink,
                bbox=dict(boxstyle="square,pad=0.15", facecolor=fill, edgecolor="none"))


def state_handles(states):
    return [Patch(facecolor=STATES[s][0], hatch=STATES[s][1], edgecolor=HATCH_INK.get(s, STATES[s][0]),
                  label=s.capitalize()) for s in states]


# Figure 5.1 -----------------------------------------------------------------

NODE_POSITIONS = {"s1": (0.5, 1.08), "s2": (0.0, 0.60), "s3": (1.0, 0.60), "s4": (0.0, 0.0), "s5": (1.0, 0.0)}
LINK_STYLES = {"forwarding": dict(color="#1B7A43", linewidth=3.0, linestyle="-"),
               "blocked": dict(color="#7A8088", linewidth=1.5, linestyle=(0, (5, 3))),
               "failed": dict(color="#B3261E", linewidth=1.5, linestyle=(0, (1, 2)))}


def endpoint_box(state):
    """Fill the port label only where that endpoint itself does not forward."""
    if state == "forwarding":
        return dict(facecolor="white", edgecolor="#1B7A43", linewidth=0.8), INK
    if state == "disabled":
        return dict(facecolor="white", edgecolor="#B3261E", linewidth=0.8, linestyle=":"), "#B3261E"
    return dict(facecolor="#4A4F57", edgecolor="#4A4F57", linewidth=0.8), "white"


def fig_topology(repo, out):
    fig, axes = plt.subplots(2, 3, figsize=(9.2, 7.4))
    for index, (ax, topology) in enumerate(zip(axes.flat, ev.python_topologies(repo))):
        for link in topology["links"]:
            (ax0, ay0), (bx0, by0) = (NODE_POSITIONS[end[0]] for end in link["ends"])
            ax.plot([ax0, bx0], [ay0, by0], zorder=2 if link["kind"] == "forwarding" else 1,
                    **LINK_STYLES[link["kind"]])
            if link["kind"] == "failed":
                ax.plot((ax0 + bx0) / 2, (ay0 + by0) / 2, marker="x", color="#B3261E", markersize=10,
                        markeredgewidth=2.4, zorder=3)
            length = ((bx0 - ax0) ** 2 + (by0 - ay0) ** 2) ** 0.5
            for (_, port, role, state), (x, y), (tx, ty) in zip(
                    link["ends"], ((ax0, ay0), (bx0, by0)), ((bx0, by0), (ax0, ay0))):
                # Horizontal links need more room to clear the wide node box.
                offset = (0.29 if ty == y else 0.24 if tx != x else 0.17) / length
                box, ink = endpoint_box(state)
                ax.text(x + (tx - x) * offset, y + (ty - y) * offset, f"{port}{ev.REPORT_ROLE[role]}",
                        ha="center", va="center", fontsize=8.5, color=ink, zorder=5,
                        bbox=dict(boxstyle="round,pad=0.18", **box))
        for bridge, (x, y) in NODE_POSITIONS.items():
            root = bridge == topology["root"]
            ax.text(x, y, f"{bridge}{' root' if root else ''}\ncost {topology['costs'][bridge]}",
                    ha="center", va="center", fontsize=8.5, weight="bold", color=INK if root else "white", zorder=6,
                    bbox=dict(boxstyle="round,pad=0.35", facecolor="#F6C860" if root else NAVY,
                              edgecolor=INK if root else NAVY, linewidth=1.8 if root else 0.8))
        ax.set_title(f"({'abcdef'[index]}) {SCENARIO[topology['name']]}", fontsize=10, weight="bold", pad=15)
        ax.text(0.5, 1.245, topology["change"], ha="center", fontsize=8.5, color=MUTED)
        ax.set(xlim=(-0.2, 1.2), ylim=(-0.12, 1.21))
        ax.axis("off")
    box = dict(marker="s", linestyle="none", markersize=10)
    fig.legend(handles=[
        Line2D([], [], label="Forwarding link (both endpoints forward)", **LINK_STYLES["forwarding"]),
        Line2D([], [], label="Link with one blocked endpoint", **LINK_STYLES["blocked"]),
        Line2D([], [], label="Failed link", marker="x", markeredgewidth=2, **LINK_STYLES["failed"]),
        Line2D([], [], label="Root Bridge", markerfacecolor="#F6C860", markeredgecolor=INK, **box),
        Line2D([], [], label="Forwarding port", markerfacecolor="white", markeredgecolor="#1B7A43", **box),
        Line2D([], [], label="Blocked port", markerfacecolor="#4A4F57", markeredgecolor="#4A4F57", **box),
    ], loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.045))
    fig.text(0.5, 0.012, "Port label = local port number + role:  R Root,  D Designated,  N Non-designated,  X Disabled."
             "   Cost = Root Path Cost.", ha="center", fontsize=8.5, color=INK)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.93, bottom=0.14, wspace=0.05, hspace=0.2)
    save(fig, out, "figure_5_1")


# Figure 5.2 -----------------------------------------------------------------

PYTHON_PANELS = [
    ("normal", ["s2-eth1", "s3-eth2"]),
    ("priority_change", ["s3-eth2", "s4-eth2", "s4-eth1"]),
    ("link_failure", ["s2-eth1", "s4-eth2", "s4-eth1"]),
    ("blocked_link_failure", ["s4-eth3", "s5-eth3", "s4-eth1"]),
    ("short_forward_delay", ["s2-eth1", "s3-eth2"]),
]
PYTHON_AXIS = (-4.0, 36.0)


def fig_python_timeline(repo, out):
    convergence = ev.python_convergence(repo)
    heights = [len(ports) for _, ports in PYTHON_PANELS]
    fig, axes = plt.subplots(len(PYTHON_PANELS), 1, figsize=(7.4, 8.2), sharex=True,
                             gridspec_kw=dict(height_ratios=heights, hspace=0.75))
    for index, (ax, (case, ports)) in enumerate(zip(axes, PYTHON_PANELS)):
        if ev.python_observed_seconds(repo, case) < PYTHON_AXIS[1]:
            raise ValueError(f"{case}: axis exceeds the recorded observation window")
        for y, port in enumerate(ports):
            states = [(PYTHON_AXIS[0] if t is None else t, s) for t, s in ev.python_port_states(repo, case, port)]
            brief = None
            for (start, state), (end, _) in zip(states, states[1:] + [(PYTHON_AXIS[1], None)]):
                if start == end:
                    continue
                if end - start < 0.2:  # too short to see at this scale: say so instead
                    brief = f"{state.capitalize()} for {1000 * (end - start):.0f} ms, then {{}}"
                    continue
                band(ax, y, start, end, state, label=brief is None)
                if brief:
                    fill, _, ink = STATES[state]
                    ax.text(start + 0.6, y, brief.format(state.capitalize()), ha="left", va="center",
                            fontsize=8, color=ink)
                    brief = None
        end = convergence[case]
        ax.axvline(0, color=MUTED, linewidth=1)
        ax.axvline(end, color=INK, linewidth=1.4, linestyle=(0, (5, 3)))
        ax.annotate(f"converged {end:.3f} s", (end, 1), xycoords=("data", "axes fraction"), xytext=(0, 2),
                    textcoords="offset points", ha="center" if end else "left", fontsize=8.5, weight="bold")
        ax.set_yticks(range(len(ports)), ports)
        ax.set_ylim(len(ports) - 0.5, -0.5)
        ax.set_title(f"({'abcde'[index]}) {SCENARIO[case]}", loc="left", weight="bold", x=-0.09, pad=15)
        ax.tick_params(axis="y", length=0)
        ax.tick_params(axis="x", length=3 if index == len(PYTHON_PANELS) - 1 else 0)
    axes[-1].set_xlim(*PYTHON_AXIS)
    axes[-1].set_xlabel("Simulated time relative to the scenario trigger (s)")
    handles = state_handles(["blocking", "listening", "learning", "forwarding", "disabled"])
    handles.append(Line2D([], [], color=INK, linewidth=1.4, linestyle=(0, (5, 3)), label="Convergence"))
    fig.legend(handles=handles, loc="upper center", ncol=6, bbox_to_anchor=(0.5, 0.975),
               columnspacing=1.2, handletextpad=0.5)
    fig.text(0.5, 0.045, "Timer-driven port states only; the model does not simulate frame forwarding or MAC learning.\n"
             "Bands left of 0 s show the settled state before the trigger. No later transition was recorded in the 90 s window.",
             ha="center", va="top", fontsize=8, color=MUTED)
    save(fig, out, "figure_5_2")


# Figures 5.6 and 5.11 --------------------------------------------------------

def fig_ovs_statistics(repo, out):
    runs = ev.ovs_runs(repo)
    n = len(runs[ev.OVS_CASES[0]])
    if any(len(values) != n for values in runs.values()):
        raise ValueError("scenarios have different numbers of repetitions")
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for x, case in enumerate(ev.OVS_CASES):
        mean, sd = statistics.mean(runs[case]), statistics.stdev(runs[case])
        ax.bar(x, mean, 0.5, color=LIGHT, edgecolor=NAVY, linewidth=0.8, label=f"Mean (n = {n} runs)" if x == 0 else None)
        ax.errorbar(x - 0.15, mean, yerr=sd, color=INK, capsize=6, linewidth=1.3, linestyle="none",
                    label="± 1 sample SD (n − 1)" if x == 0 else None)
        ax.scatter([x + 0.02 + 0.08 * i for i in range(n)], runs[case], s=34, color=NAVY, edgecolor="white",
                   linewidth=0.9, zorder=3, label=f"Individual runs 1–{n}, left to right" if x == 0 else None)
        ax.text(x, mean + sd + 1.6, f"{mean:.3f} ± {sd:.3f} s", ha="center", fontsize=9, weight="bold")
    ax.set_xticks(range(len(ev.OVS_CASES)), [SCENARIO[c] for c in ev.OVS_CASES])
    ax.tick_params(axis="x", length=0)
    ax.set_ylabel("Sampled convergence time (s)")
    ax.set_ylim(0, 60)
    ax.grid(axis="y")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3, columnspacing=1.4)
    save(fig, out, "figure_5_6")


def fig_python_vs_ovs(repo, out):
    runs, simulated = ev.ovs_runs(repo), ev.python_convergence(repo)
    width = 0.34
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for x, case in enumerate(ev.OVS_CASES):
        for side, value, style in (
                (-1, simulated[case], dict(color=LIGHT, hatch="////", edgecolor=NAVY,
                                           label="Python: simulated event time")),
                (1, statistics.mean(runs[case]), dict(color=NAVY, edgecolor=NAVY,
                                                      label=f"OVS: sampled wall-clock time, mean of {len(runs[case])} runs"))):
            if x:
                style.pop("label")
            ax.bar(x + side * (width + 0.03) / 2, value, width, linewidth=0.8, **style)
            ax.text(x + side * (width + 0.03) / 2, value + 1, f"{value:.3f}", ha="center", fontsize=9)
    ax.set_xticks(range(len(ev.OVS_CASES)), [SCENARIO[c] for c in ev.OVS_CASES])
    ax.tick_params(axis="x", length=0)
    ax.set_ylabel("Convergence time (s)")
    ax.set_ylim(0, 60)
    ax.grid(axis="y")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2)
    ax.text(0.5, -0.27, "The two approaches define and measure convergence differently; this is not a speed benchmark.",
            transform=ax.transAxes, ha="center", fontsize=8, color=MUTED)
    save(fig, out, "figure_5_11")


# Figure 5.7 -----------------------------------------------------------------

OVS_RUN = "run-1"
OVS_ROWS = [("normal", "s2-eth1"), ("normal", "s3-eth3"), ("priority_change", "s4-eth2"),
            ("link_failure", "s4-eth2"), ("link_failure", "s3-eth2")]


def fig_ovs_timeline(repo, out):
    fig, ax = plt.subplots(figsize=(7.6, 4.5))
    for y, (case, port) in enumerate(OVS_ROWS):
        parts = ev.segments(ev.ovs_samples(repo, OVS_RUN, case, port))
        for start, end, state in parts:
            band(ax, y, start, end, state, height=0.46, min_label=8)
            if state == "blocking" and end - start > 5:
                ax.annotate("", (start, y - 0.34), (end, y - 0.34),
                            arrowprops=dict(arrowstyle="<->", color=INK, linewidth=0.9, shrinkA=0, shrinkB=0))
                ax.text((start + end) / 2, y - 0.38, f"additional Blocking ≈ {end - start:.1f} s",
                        ha="center", va="bottom", fontsize=8)
        first = next(start for start, _, state in parts if state == "forwarding")
        ax.plot(first, y - 0.33, marker="v", color=INK, markersize=6)
        ax.text(first, y - 0.44, f"{first:.3f} s", ha="center", va="bottom", fontsize=8, weight="bold")
    ax.set_yticks(range(len(OVS_ROWS)), [f"{SCENARIO[case]}\n{port}" for case, port in OVS_ROWS])
    ax.set_ylim(len(OVS_ROWS) - 0.6, -0.75)
    ax.set_xlim(0, 60)
    ax.set_xlabel(f"Wall-clock time relative to the scenario trigger (s), primary {OVS_RUN}")
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x")
    handles = state_handles(["blocking", "listening", "learning", "forwarding"])
    handles.append(Line2D([], [], color=INK, marker="v", linestyle="none", label="First Forwarding sample"))
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=5, columnspacing=1.2, handletextpad=0.5)
    fig.text(0.5, -0.02, "A band starts at the first OVSDB sample showing that state (about 1 s polling), not at the exact internal\n"
             "transition. Bands end at the last recorded sample. Timer expirations were not recorded in this dataset.",
             ha="center", va="top", fontsize=8, color=MUTED)
    save(fig, out, "figure_5_7")


# Figure 5.7a ----------------------------------------------------------------

DIAGNOSTIC_TRIALS = [("run-1.json", "Supplementary run-1"), ("capture.json", "Supplementary capture run")]
EXPIRY_INK = "#B3261E"


def fig_timer_diagnostic(repo, out):
    fig, axes = plt.subplots(2, 2, figsize=(9.6, 5.6), gridspec_kw=dict(width_ratios=[1.75, 1], hspace=0.5, wspace=0.04))
    for index, (source, title) in enumerate(DIAGNOSTIC_TRIALS):
        trial = ev.link_failure_diagnostic(repo, source)
        rows = [trial["old_root"], trial["new_root"]]
        expired, first = trial["expired"], trial["first"]
        zoom = (expired - 1.6, expired + 2.5)
        for ax, full in zip(axes[index], (True, False)):
            for y, port in enumerate(rows):
                samples = trial["ports"][port]
                if full:
                    for start, end, state in ev.segments([(t, state) for t, (_, state) in samples]):
                        band(ax, y, start, end, state, height=0.42)
                    continue
                for start, end, (role, state) in ev.segments(samples):
                    if end < zoom[0] or start > zoom[1]:
                        continue
                    left, right = max(start, zoom[0]), min(end, zoom[1])
                    band(ax, y, left, right, state, height=0.42, label=False)
                    if right - left > 0.5:
                        fill, _, ink = STATES[state]
                        # Keep the label clear of the expiration line.
                        clear = expired if left < expired < right else right
                        name = "Non-desig." if role == "alternate" else role.capitalize()
                        ax.text((left + clear) / 2, y, f"{name}\n"
                                f"{state.capitalize()}", ha="center", va="center", fontsize=6.8, color=ink,
                                bbox=dict(boxstyle="square,pad=0.1", facecolor=fill, edgecolor="none"))
                times = [t for t, _ in samples if zoom[0] < t < zoom[1]]
                ax.plot(times, [y + 0.29] * len(times), marker="|", color=INK, linestyle="none", markersize=6)
            ax.plot([expired, expired], [-0.42, 1.21], color=EXPIRY_INK, linewidth=1.4, linestyle=(0, (4, 2)), zorder=4)
            ax.plot(expired, -0.42, marker="D", color=EXPIRY_INK, markersize=7, zorder=5, clip_on=False)
            ax.set_ylim(1.75, -0.55)
            ax.tick_params(axis="y", length=0)
        main, detail = axes[index]
        main.axvline(0, color=INK, linewidth=1.6)
        main.text(expired + 0.9, -0.42, f"Message Age Timer expired on {rows[0]}: {expired:.3f} s", ha="left",
                  va="center", fontsize=8.2, color=INK)
        for state in ("listening", "learning", "forwarding"):
            main.plot(first[state], 1.27, marker="o", color="white", markeredgecolor=INK, markeredgewidth=1.3, markersize=6)
            main.text(first[state], 1.36, f"{first[state]:.3f} s", ha="center", va="top", fontsize=8.2)
        main.set_yticks([0, 1], [f"{rows[0]}\nprevious\nRoot Port", f"{rows[1]}\nreplacement\nRoot Port"])
        main.set_xlim(-0.6, 55)
        main.set_title(f"({'ab'[index]}) {title}: link s1–s2 fails at t = 0", loc="left", weight="bold")
        detail.plot(first["listening"], 1.27, marker="o", color="white", markeredgecolor=INK, markeredgewidth=1.3, markersize=6)
        detail.text(first["listening"] + 0.15, 1.37, f"first Listening sample\n{trial['gap']:.3f} s after expiration",
                    ha="left", va="top", fontsize=7.8)
        detail.set_yticks([])
        detail.set_xlim(*zoom)
        detail.set_title("Detail around the expiration", loc="left", fontsize=8.8)
        detail.spines["left"].set_visible(False)
    for ax in axes[1]:
        ax.set_xlabel("Time since link failure (s)")
    handles = state_handles(["blocking", "listening", "learning", "forwarding"]) + [
        Line2D([], [], color=EXPIRY_INK, marker="D", linestyle=(0, (4, 2)), label="Logged timer expiration (DEBUG)"),
        Line2D([], [], color=INK, marker="o", markerfacecolor="white", linestyle="none", label="First OVSDB sample of the state"),
        Line2D([], [], color=INK, marker="|", linestyle="none", label="Sample times (detail)")]
    fig.legend(handles=handles, loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.05), columnspacing=1.4)
    fig.text(0.5, 0.005, "The expiration precedes the first observed Listening state of the replacement Root Port. The gaps include the ~1 s sampling\n"
             "delay and are not internal processing latencies. DEBUG logging was rate-limited, so the event sequence is incomplete.",
             ha="center", va="top", fontsize=8, color=MUTED)
    save(fig, out, "figure_5_7a")


# Figure 5.8 -----------------------------------------------------------------

def fig_bpdu(repo, out):
    counts = ev.bpdu_counts(repo / ev.PRIMARY_OVS / "stp.pcap")
    values = [counts[key] for key in ("flags00", "tc", "tc_tca", "tcn")]
    positions = [0, 1, 2, 3.4]
    fig, ax = plt.subplots(figsize=(6.4, 3.9))
    ax.bar(positions[:3], values[:3], 0.55, color=LIGHT, edgecolor=NAVY, linewidth=0.8)
    ax.bar(positions[3], values[3], 0.55, color="#F3D9B1", edgecolor="#8A5A12", hatch="////", linewidth=0.8)
    for x, value in zip(positions, values):
        ax.text(x, value + 1.5, str(value), ha="center", weight="bold")
    ax.set_xticks(positions, ["No flags\n(0x00)", "TC only\n(0x01)", "TC + TCA\n(0x81)", "No flags\nfield"])
    ax.tick_params(axis="x", length=0)
    for left, right, label in ((-0.35, 2.35, f"Configuration BPDUs (type 0x00), by flags: {sum(values[:3])}"),
                               (2.85, 3.95, f"TCN BPDUs\n(type 0x80): {values[3]}")):
        ax.plot([left, right], [-0.2, -0.2], transform=ax.get_xaxis_transform(), color=INK, linewidth=1, clip_on=False)
        ax.text((left + right) / 2, -0.225, label, transform=ax.get_xaxis_transform(), ha="center", va="top", fontsize=9)
    ax.set_ylabel("Captured frames")
    ax.set_xlim(-0.5, 4.0)
    ax.set_ylim(0, 90)
    ax.grid(axis="y")
    save(fig, out, "figure_5_8")
    return values


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=here.parent,
                        help="ET4230-STP repository root (default: parent of report-figures)")
    parser.add_argument("--out", type=Path, default=here / "output",
                        help="output directory (default: report-figures/output)")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for draw in (fig_topology, fig_python_timeline, fig_ovs_statistics, fig_ovs_timeline,
                 fig_timer_diagnostic, fig_python_vs_ovs):
        draw(args.repo, args.out)
    counts = fig_bpdu(args.repo, args.out)
    print(f"Wrote 7 figures (PNG and SVG) to {args.out}; BPDU counts (0x00, TC, TC+TCA, TCN) = {counts}")


if __name__ == "__main__":
    main()
