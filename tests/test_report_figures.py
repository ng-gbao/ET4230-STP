"""Check the values behind the report figures against the committed evidence."""

from pathlib import Path
import statistics
import sys
import xml.etree.ElementTree as ET

import pytest

import evidence as ev

ROOT = Path(__file__).resolve().parents[1]
FIGURES = ["figure_5_1", "figure_5_2", "figure_5_6", "figure_5_7", "figure_5_7a", "figure_5_8", "figure_5_11"]


def test_python_topologies_have_four_forwarding_links_and_exact_endpoints():
    topologies = {t["name"]: t for t in ev.python_topologies(ROOT)}
    assert len(topologies) == 6
    for topology in topologies.values():
        kinds = [link["kind"] for link in topology["links"]]
        assert len(kinds) == 8
        assert kinds.count("forwarding") == 4
        for link in topology["links"]:
            states = [end[3] for end in link["ends"]]
            # A blocked link has exactly one blocked end; its peer still forwards.
            assert states.count("blocking") == (1 if link["kind"] == "blocked" else 0)
    assert topologies["priority_change"]["root"] == "s3"
    assert [l["name"] for l in topologies["link_failure"]["links"] if l["kind"] == "failed"] == ["s1-s2"]
    link = next(l for l in topologies["normal"]["links"] if l["name"] == "s2-s3")
    assert [(bridge, port, ev.REPORT_ROLE[role]) for bridge, port, role, _ in link["ends"]] == [
        ("s2", 2, "D"), ("s3", 2, "N")]


def test_python_port_states_are_relative_to_the_trigger():
    assert ev.python_port_states(ROOT, "link_failure", "s4-eth2") == [
        (None, "blocking"), (0.01, "listening"), (15.01, "learning"), (30.01, "forwarding")]
    assert ev.python_port_states(ROOT, "normal", "s3-eth2") == [(0, "listening"), (0.02, "blocking")]


def test_primary_statistics_exclude_supplementary_runs():
    runs = ev.ovs_runs(ROOT)
    assert {case: len(values) for case, values in runs.items()} == dict.fromkeys(ev.OVS_CASES, 3)
    assert [round(statistics.mean(runs[case]), 3) for case in ev.OVS_CASES] == [52.222, 31.301, 49.435]
    assert [round(statistics.stdev(runs[case]), 3) for case in ev.OVS_CASES] == [0.851, 0.248, 0.803]


def test_primary_bpdu_counts():
    assert ev.bpdu_counts(ROOT / ev.PRIMARY_OVS / "stp.pcap") == {"flags00": 24, "tc": 78, "tc_tca": 7, "tcn": 8}


def test_segments_never_extend_past_the_last_sample():
    assert ev.segments([(0.1, "blocking"), (1.1, "blocking"), (2.1, "listening"), (3.1, "listening")]) == [
        (0.1, 2.1, "blocking"), (2.1, 3.1, "listening")]


def test_expirations_are_assigned_to_their_own_phase(tmp_path):
    log = tmp_path / "debug.log"
    log.write_text(
        "2026-01-01T00:00:21.000Z|00001|stp|DBG|bridge: s4, port: s4-eth1, message age timer expired\n"
        "2026-01-01T00:01:00.000Z|00002|stp|DBG|Dropped 9 log messages in last 1 seconds\n"
        "2026-01-01T00:01:19.250Z|00003|stp|DBG|bridge: s4, port: s4-eth1, message age timer expired\n")
    events = ev.message_age_expirations(log)
    assert len(events) == 2
    start = 1767225600.0  # 2026-01-01T00:00:00Z
    baseline = {"started_epoch_s": start, "samples": [{"elapsed_s": 55.0}]}
    failure = {"started_epoch_s": start + 60, "samples": [{"elapsed_s": 50.0}]}
    assert ev.expirations_in_phase(events, baseline) == [(21.0, "s4", "s4-eth1")]
    assert ev.expirations_in_phase(events, failure) == [(19.25, "s4", "s4-eth1")]


@pytest.mark.parametrize("source, expired, listening, learning, forwarding, gap", [
    ("run-1.json", 18.573, 18.670, 34.165, 48.625, 0.097),
    ("capture.json", 19.116, 19.386, 34.674, 48.950, 0.270),
])
def test_diagnostic_timestamps(source, expired, listening, learning, forwarding, gap):
    trial = ev.link_failure_diagnostic(ROOT, source)
    assert trial["expired"] == pytest.approx(expired, abs=0.001)
    assert [trial["first"][s] for s in ("listening", "learning", "forwarding")] == pytest.approx(
        [listening, learning, forwarding], abs=0.001)
    assert trial["gap"] == pytest.approx(gap, abs=0.001)
    assert trial["convergence"] == forwarding


def test_all_figures_are_written(tmp_path, monkeypatch):
    pytest.importorskip("matplotlib", reason="matplotlib is only needed to draw the report figures")
    import generate_figures

    monkeypatch.setattr(sys, "argv", ["generate_figures.py", "--out", str(tmp_path)])
    generate_figures.main()
    assert {p.name for p in tmp_path.iterdir()} == {f"{n}.{ext}" for n in FIGURES for ext in ("png", "svg")}
    for name in FIGURES:
        assert ET.parse(tmp_path / f"{name}.svg").getroot().tag.endswith("svg")
