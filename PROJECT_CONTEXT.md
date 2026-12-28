# ET4230 Classic STP

The project compares a distributed discrete-event Python simulator with Classic STP (IEEE 802.1D) in Mininet + Open vSwitch. Both use [five_switch.json](experiments/five_switch.json): five bridges, eight inter-switch links, cost 19 and deterministic Bridge IDs. OVS adds five hosts on port 5; RSTP is disabled.

Implementation and experiments are complete. The [Python outputs](python-simu/output/) cover six scenarios and record 85 automated tests; nine later tests check the report-figure data. The [OVS results](mininet-ovs/output/) contain three repetitions of normal startup, priority change and link failure, plus a separate capture run. All ten OVS cases match the corresponding simulated settled root, costs, roles, states and four-edge tree. All ten post-convergence ping tests received 20/20 replies.

Simulation convergence is measured in event time; OVS convergence is the first matching wall-clock sample of a stable sequence spanning at least four seconds. The three shared scenarios yield Python times of 30.000, 30.010 and 30.010 s and OVS means of 52.222, 31.301 and 49.435 s. Startup and failure include extended observed blocking periods in OVS. The capture contains 109 Configuration and eight TCN BPDUs; advertised Hello Time changes from 2 to 1 s after configuration.

A [supplementary timer diagnostic](stp-timer-investigation/README.md) from 2026-12-28 is kept outside those statistics. Its debug log records Message Age Timer expiration on the old Root Port `s4-eth1` 18.573 and 19.116 s after link failure, just before the replacement port was first sampled in Listening. This supports stale root information as the cause of the extra wait after link failure. Its standalone Normal scenario converged in 32.732 s, so the extra startup wait is not mandatory; the cause of slow startups remains unconfirmed. The Hello Time change is explained by the OVS 3.7.1 source, which passes the configured seconds on as milliseconds and clamps them to 1 s.

Evidence establishes settled topology and reachability. Continuous packet loss, transient loops and full protocol conformance were outside the measurements. The simulator abstracts BPDU age and timer behavior and omits wire serialization and data-plane learning. The capture observes one link only.

Use [validation](docs/validation.md) for detailed analysis, [Ubuntu instructions](docs/ubuntu.md) for reproduction and evidence checks, and [screenshots](report-figures/screenshots/) for supplementary visual evidence. Original OVS files were captured at revision `88f77ca5b52d418ed92c5b7ef8e5567dc0f913c6`; subsequent maintenance preserves them. The team owns the remaining final report and presentation.

[Report figures](README.md#regenerate-the-report-figures) cover Figures 5.1, 5.2, 5.6, 5.7, 5.7a, 5.8 and 5.11. One script draws them from committed evidence, and the PNG and SVG files are tracked in [report-figures/output/](report-figures/output/). Only Figure 5.7a uses supplementary data.
