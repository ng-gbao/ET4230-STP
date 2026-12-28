# Supplementary STP timer diagnostic

Recorded on 2026-12-28 to investigate the additional waiting time seen in the primary Open vSwitch (OVS) results. This is **not** a fourth repetition: none of its values enter the primary statistics in [mininet-ovs/output/](../mininet-ovs/output/). The evidence files are original and must not be edited.

| File | Content |
|---|---|
| `experiment.log` | Harness console output |
| `stp-debug.log` | `ovs-vswitchd` log with the `stp` module at DEBUG |
| `stp-events.log` | Expiration and TCN lines selected from `stp-debug.log`, prefixed with their line numbers |
| `vlog-before.txt` | OVS log levels recorded for the experiment |
| `results/` | Harness output: one repetition of three scenarios, a separate link-failure capture, PCAP, CSVs and checksums |

The run used revision `59310c74f608c5759b1deaf3bdf620b95a8ba816`, OVS 3.7.1 and the unchanged topology and harness ([environment](results/environment.txt)). Verify the results with:

```sh
(cd stp-timer-investigation/results && sha256sum -c checksums.sha256)
```

The manifest covers `results/` only. Git history protects the four log files in this directory.

Figure 5.7a is drawn from `stp-debug.log`, `results/run-1.json` and `results/capture.json`. See the [analysis and its limits](../docs/validation.md#supplementary-timer-diagnostic).
