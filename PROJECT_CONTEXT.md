# ET4230 Classic STP

The project compares a distributed discrete-event Python simulator with Classic STP (IEEE 802.1D) in Mininet + Open vSwitch. Both use [five_switch.json](experiments/five_switch.json): five bridges, eight inter-switch links, cost 19 and deterministic Bridge IDs. OVS adds five hosts on port 5; RSTP is disabled.

Implementation and experiments are complete. The [Python outputs](python-simu/output/) cover six scenarios and 85 automated tests. The [OVS results](mininet-ovs/output/) contain three repetitions of normal startup, priority change and link failure, plus a separate capture run. All ten OVS cases match the corresponding simulated settled root, costs, roles, states and four-edge tree. All ten post-convergence ping tests received 20/20 replies.

Simulation convergence is measured in event time; OVS convergence is the first matching wall-clock sample of a stable sequence spanning at least four seconds. The three shared scenarios yield Python times of 30.000, 30.010 and 30.010 s and OVS means of 52.222, 31.301 and 49.435 s. Startup and failure include extended observed blocking periods in OVS. The capture contains 109 Configuration and eight TCN BPDUs; advertised Hello Time changes from 2 to 1 s after configuration. The internal cause remains unresolved.

Evidence establishes settled topology and reachability. Continuous packet loss, transient loops and full protocol conformance were outside the measurements. The simulator abstracts BPDU age and timer behavior and omits wire serialization and data-plane learning. The capture observes one link only.

Use [validation](docs/validation.md) for detailed analysis, [Ubuntu instructions](docs/ubuntu.md) for reproduction and evidence checks, and [screenshots](report-figures/screenshots/) for supplementary visual evidence. Original OVS files were captured at revision `88f77ca5b52d418ed92c5b7ef8e5567dc0f913c6`; subsequent maintenance preserves them. The team owns the remaining final report and presentation.

[Report figures](README.md#regenerate-the-report-figures) use the committed CSV and PCAP evidence. The plotting script writes generated PNGs separately from the original screenshots.
