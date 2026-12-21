# Validation

The six scenarios are checked against independent shortest paths and exact port roles. The first three are also compared to the Ubuntu harness expectations in tests/test_topologies.py. tests/test_measurements.py reconstructs connectivity at each event timestamp. See python-simu/output/python.log and python-simu/output/pytest.xml for the run.

Control convergence uses the final bridge ID, root selection or port role event relative to the trigger. Port convergence uses the final state transition. Their maximum gives simulated convergence. A zero can mean an event at the trigger or no later change. Restoration starts at the trigger and ends at the start of the last uninterrupted connected interval. Equal-time transitions are grouped. The final Max Age stability window is excluded.

OVS polls tables sequentially, waits one second between rounds and requires matching samples spanning at least four seconds within a 90 s deadline. Timing ends at the first matching sample of the accepted sequence. Startup includes net.start and configuration. Changes use the moment before the command. Five host ports must forward before pingAll checks 20 directed pairs. These probes establish post-convergence reachability only. Failed links require both endpoints administratively and operationally down. The completed runtime measurements below were collected using the [Ubuntu procedure](ubuntu.md).

## Independent oracle

The oracle lives in `tests/test_topologies.py`. Given the input graph and its down links, Floyd–Warshall finds distances within each component. The oracle selects the component’s lowest Bridge ID and restricts each non-root bridge’s parent candidates to links on a minimum-cost path. Among those it checks the documented sender and port tie-breakers. Each link’s designated endpoint is independently selected using its endpoint costs and Bridge IDs. The oracle checks selected parents, root IDs and costs, port roles, exact forwarding-edge sets, component reachability and a forest edge count of *bridges − components*. This graph computation runs only in the tests.

Eight fixed test configurations cover a single bridge, two bridges, triangle, square, chorded square, full mesh, weighted parallel links and disconnected components including an isolated bridge. Each of five scenario configurations is also run with seeds 4230–4234. Each seed uses an isolated Python `Random` instance, a base cycle, seeded additional edges and 4–8 bridges. Odd seeds use equal costs and even seeds sample from 4, 19 and 38. Tests allow at least one Max Age without a tracked state change before evaluating each checkpoint.

## Limits of the evidence

The oracle tests settled outcomes on small topologies. In between checkpoints the simulator can briefly use outdated BPDU information or have an incomplete or cyclic data graph. The finite advertisement lifetime, per-port cache, fixed propagation, shared timers and simultaneous endpoint link detection are simplifications. With an artificially high propagation delay or long path, relayed information can expire before reaching all bridges. There is no full convergence proof, malformed wire-frame handling or per-frame forwarding validation. The experiment runner requires a connected final topology; disconnected components are checked directly in the simulator tests.


## Final simulation results

The [shared configuration](../experiments/five_switch.json) contains five switches, eight links, cost 19 per link, initial priority 32768 and MACs ending in 01 through 05. The simulator uses 10 ms propagation, 2 s Hello, 20 s Max Age and 15 s Forward Delay. Dynamic events occur at 90 s. The committed [JSON](../python-simu/output/summary.json), [summary](../python-simu/output/summary.csv), [ports](../python-simu/output/ports.csv) and [timeline](../python-simu/output/timeline.csv) record all six cases.

| Case | Root | Costs s1–s5 | Control (ms) | Convergence (s) | Forwarding / blocking / disabled ports | Tree |
|---|---|---|---:|---:|---|---|
| normal | s1 | 0,19,19,38,38 | 30 | 30.000 | 12/4/0 | A |
| priority_change | s3 | 19,19,0,19,19 | 20 | 30.010 | 12/4/0 | B |
| link_failure | s1 | 0,38,19,38,38 | 30 | 30.010 | 11/3/2 | B |
| blocked_link_failure | s1 | 0,19,19,38,38 | 0 | 0.000 | 11/3/2 | A |
| higher_path_cost | s1 | 0,38,19,38,38 | 30 | 30.000 | 12/4/0 | B |
| short_forward_delay | s1 | 0,19,19,38,38 | 30 | 24.000 | 12/4/0 | A |

Tree A comprises s1–s2, s1–s3, s2–s4, s2–s5. Tree B comprises s1–s3, s2–s3, s3–s4, s3–s5. Each is a connected, acyclic graph of five bridges and four links. Connectivity restoration equals convergence in these six recorded cases. Lowering s3 priority to 4096 elects s3; equal priorities elect the lowest MAC, s1. Increasing s1–s2 cost to 100 redirects s2 through s3; losing the already blocked s4–s5 link leaves tree A intact. Shortening Forward Delay to 12 s reduces simulated convergence to 24 s.

The following role table uses switch-local port numbers from the configuration (R = root, D = designated, A = alternate, X = disabled). R/D forward at settlement, A blocks, X is disabled. All ports appear in ascending order per switch. A forwarding link requires both endpoint ports to forward; a designated port facing a blocked peer still counts as a forwarding port.

| Case | s1 (1–2) | s2 (1–4) | s3 (1–4) | s4 (1–3) | s5 (1–3) |
|---|---|---|---|---|---|
| normal / short_forward_delay | DD | RDDD | RADD | RAD | RAA |
| priority_change | DR | ARDD | DDDD | ARD | ARA |
| link_failure | XD | XRDD | RDDD | ARD | ARA |
| blocked_link_failure | DD | RDDD | RADD | RAX | RAX |
| higher_path_cost | DD | ARDD | RDDD | ARD | ARA |

The existing JUnit evidence and a fresh offline pytest execution confirm 85 passing tests. Coverage includes the shortest-path oracle, BPDU ordering and expiry, port transitions, connectivity measurements, exported schemas and mocked OVS harness safeguards.

## Completed Mininet + OVS trials

The actual Ubuntu [environment](../mininet-ovs/output/environment.txt) records OVS 3.7.1 and Mininet 2.3.0 at revision `88f77ca5b52d418ed92c5b7ef8e5567dc0f913c6`. The harness requests Classic STP (IEEE 802.1D), disables RSTP (IEEE 802.1w), assigns one host per switch and uses no controller. Every dynamic trial begins with a verified normal baseline.

| Scenario | Run 1 (s) | Run 2 (s) | Run 3 (s) | Min (s) | Mean (s) | Max (s) | Sample SD (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| normal | 52.967 | 52.405 | 51.295 | 51.295 | 52.222 | 52.967 | 0.851 |
| priority_change | 31.444 | 31.015 | 31.445 | 31.015 | 31.301 | 31.445 | 0.248 |
| link_failure | 50.359 | 48.904 | 49.041 | 48.904 | 49.435 | 50.359 | 0.803 |

The sample standard deviation uses n−1 (n=3). The [three original JSONs](../mininet-ovs/output/) ([1](../mininet-ovs/output/run-1.json), [2](../mininet-ovs/output/run-2.json), [3](../mininet-ovs/output/run-3.json)) reproduce all four CSVs byte-for-byte using the existing exporter. All nine trials and the [separate capture trial](../mininet-ovs/output/capture.json) match the first three Python rows above for costs, per-port roles/states and forwarding edges. Root IDs are 8000.020000000001 for s1 and 1000.020000000003 for s3 (hex priority and MAC). All five host ports forward and all 20 directed probes succeed per trial (200/200 total). Both failed-link endpoints are administratively and operationally down. The capture trial has a 51.250 s startup baseline and 50.017 s failure convergence; it is excluded from repeated-run statistics.

See [summary](../mininet-ovs/output/ovs-summary.csv), [statistics](../mininet-ovs/output/ovs-statistics.csv), [ports](../mininet-ovs/output/ovs-ports.csv), [timeline](../mininet-ovs/output/ovs-timeline.csv) and [ping logs](../mininet-ovs/output/run-1.log). The OVS means exceed simulation by 22.222, 1.291 and 19.425 s respectively. These are comparisons of different measurement definitions, with startup including configuration and sampling overhead.

### Timeline analysis

The recorded samples reveal where the additional time occurs. Examples below give elapsed seconds relative to each scenario trigger.

| Case | Port | Run 1 state sequence (s) | Run 2 sequence (s) | Run 3 sequence (s) |
|---|---|---|---|---|
| Normal | s2-eth1 | listen 0.21, block 3.27, listen 22.50, learn 37.69, forward 52.97 | listen 0.61, block 4.11, listen 21.58, learn 37.10, forward 51.38 | listen 0.35, block 2.40, listen 21.66, learn 35.99, forward 51.30 |
| Priority change | s4-eth2 | block 0.02, listen 1.03, learn 16.25, forward 31.44 | block 0.02, listen 1.04, learn 15.80, forward 31.02 | block 0.02, listen 1.04, learn 16.23, forward 31.44 |
| Link failure | s4-eth2 | block 0.02, listen 20.39, learn 35.71, forward 50.36 | block 0.07, listen 19.51, learn 33.78, forward 48.90 | block 0.03, listen 19.45, learn 33.75, forward 49.04 |

Startup also shows s3-eth3 returning from blocking to listening around 21–23 s. Failure shows s3-eth2 and s5-eth2 remaining blocked until about 19–20 s. Priority change starts the listening/learning sequence promptly. These observations explain much of the timing gap: extra blocking precedes approximately two 15-second state intervals. The 20-second Max Age advertised in the capture is consistent with an aging hypothesis, but internal timer expiry and the decisive BPDUs on these other ports were not recorded. Startup also includes bridge setup and early elections. A specific implementation-level cause cannot be established from sampled state alone.

### Packet capture

[stp.pcap](../mininet-ovs/output/stp.pcap) was captured on s1-eth2 (s1–s3), with a destination MAC filter 01:80:c2:00:00:00. Independent decoding using tcpdump and Python PCAP record parsing confirms 117 frames, 109 Configuration BPDUs (type 0x00) and eight TCN BPDUs (type 0x80), all protocol version 0. The [capture log](../mininet-ovs/output/capture.log) records 117 captured, 118 received by filter and zero kernel drops. The capture is single-interface evidence.

Frame 20 (17.504034 s after first captured frame) carries root and bridge ID 32768/0/02:00:00:00:00:01, cost 0, port ID 0x8002, Message Age 0, Max Age 20 s, Hello Time 1 s, Forward Delay 15 s, flags 0x00. Frame 4 carries s3 bridge ID 32768/0/02:00:00:00:00:03, root s1, cost 19, port 0x8001 and Message Age 1/256 s. The remaining Configuration frames have Message Age 0.

Of 109 Configuration BPDUs, 24 have flags 0x00, 78 have TC only (0x01), and seven have TC plus TCA (0x81). TCN BPDUs have no Configuration timer or flag fields. The final notification and acknowledgment exchange is:

| Frame | Time relative to failure trigger (s) | Sender | BPDU |
|---|---:|---|---|
| 112 | 49.062 | s3-side MAC | TCN |
| 113 | 49.568 | s1-side MAC | Configuration, TC + TCA |
| 114 | 49.568 | s3-side MAC | TCN |
| 115 | 50.575 | s1-side MAC | Configuration, TC + TCA |

The failure trigger epoch is 1797756711.035723; the startup trigger is 1797756655.713053. Frame 20 is about 17.581 s after startup. The late TCN exchange aligns with the final forwarding transitions at 50.017 s in the capture trial, allowing for sampled timing and approximate monotonic-to-epoch conversion.

The first two Configuration BPDUs use initial bridge identifiers and advertise Hello Time 2 s. The subsequent 107 advertise 1 s with the configured root identity. The 105 intervals between consecutive configured s1 Configuration BPDUs have minimum 0.996 s, median 1.002 s, mean 1.018 s and maximum 1.495 s. All Configuration BPDUs advertise Max Age 20 s and Forward Delay 15 s. The harness requests 2 s Hello, so the packet evidence establishes a discrepancy between request and advertisement; it does not identify the internal OVS configuration or timer mechanism responsible.

### Supplementary screenshots

- [Terminal OVS results](../report-figures/screenshots/terminal-ovs-results.png) shows the summary and statistics CSVs.
- [Terminal pingAll](../report-figures/screenshots/terminal-pingall.png) shows the three successful post-convergence probes in run 1.
- [Wireshark Configuration BPDU](../report-figures/screenshots/wireshark-configuration-bpdu.png) shows frame 20 decoded fields.
- [Wireshark TCN BPDU](../report-figures/screenshots/wireshark-tcn-bpdu.png) shows frames 112–115 and the selected TCN. The original PCAP supplies the acknowledgment flag values.

The original CSV, JSON, logs and PCAP remain the primary evidence. Post-convergence reachability and settled four-link trees establish the final state; transient packet loss and transient loops require different measurements. OVS polls sequentially, so exact ordering within a polling round is unresolved. Three repetitions characterize this VM and workload, with limited statistical generalizability. No RSTP experiments or hardware measurements were performed.
