# Technical audit and validation

## Audit findings

| Area | Evidence and disposition |
| --- | --- |
| Bridge IDs and input validation | On the baseline, `BridgeID(4096.0, "02:00:00:00:00:01")` produced `4096.0/02:00:00:00:00:01`. A link naming an unknown bridge raised a bare `KeyError`. Priority, port and cost fields now reject non-integers, including booleans. An unknown endpoint reports an invalid link by name. Regression tests cover these inputs. |
| Root election and port vectors | The simulator ranks the received root ID, total cost, sender Bridge ID, sender Port ID and local Port ID. The independent graph tests derive minimum costs and check the complete settled role and state at both ends of every link. They cover equal-cost sender and parallel-port ties, priority outranking MAC, and re-election within a partition. |
| BPDU lifecycle and event queue | Focused tests demonstrate periodic refresh and expiry, cancellation of stale in-flight BPDUs after a flap, and insertion order for tied events. The multi-change tests verify settled snapshots after link failures, recovery, priority restoration and partition rejoin. |
| Timing | The existing six experiment timelines and convergence values were reproduced. The exports now explicitly label simulated time and expose the observation-window requirement and end-to-end forwarding connectivity restoration. Tests re-run the graph at the reported event times and check a synthetic trace where connectivity restoration precedes the final port-state event. |
| OVSDB and interface mapping | The original parser raised `ValueError` on a mocked OVSDB table with reversed `status` and `name` headings. The original verification also depended on the traversal order of the configured links. The harness uses headings and logical bridge/port keys. Static tests cover reordering, malformed OVSDB maps and Mininet-provided interface names. |
| OVS link-down and polling | Mininet 2.3.0 logs interface configuration errors inside `configLinkStatus()`. The original harness only checked STP’s logical port state. It now verifies admin and carrier down on both failed interfaces, rejects a stale success after the deadline, includes observed state on timeout, and bounds each OVS command. Static tests include a mock disabled port with carrier still up and a poll that loses and regains its match. |

The Ubuntu review used Mininet’s published implementation and the OVS 3.3 schema. The schema documents dotted hexadecimal Bridge IDs, string-valued STP status maps and Interface admin and link state. [Mininet 2.3.0 source](https://github.com/mininet/mininet/blob/2.3.0/mininet/net.py) · [OVS 3.3 schema documentation](https://github.com/openvswitch/ovs/blob/v3.3.0/vswitchd/vswitch.xml)

## Independent oracle

The oracle lives in `tests/advanced/test_topologies.py`. Given the input graph and its down links, Floyd–Warshall finds distances within each component. The oracle selects the component’s lowest Bridge ID and restricts each non-root bridge’s parent candidates to links on a minimum-cost path. Among those it checks the documented sender and port tie-breakers. Each link’s designated endpoint is independently selected using its endpoint costs and Bridge IDs. The oracle checks selected parents, root IDs and costs, port roles, exact forwarding-edge sets, component reachability and a forest edge count of *bridges − components*. This graph computation runs only in the tests.

Eight fixed test configurations cover a single bridge, two bridges, triangle, square, chorded square, full mesh, weighted parallel links and disconnected components including an isolated bridge. Each of five scenario configurations is also run with seeds 4230–4234. Each seed uses an isolated Python `Random` instance, a base cycle, seeded additional edges and 4–8 bridges. Odd seeds use equal costs and even seeds sample from 4, 19 and 38. Tests allow at least one Max Age without a tracked state change before evaluating each checkpoint.

## Limits of the evidence

The oracle tests settled outcomes on small topologies. In between checkpoints the simulator can briefly use outdated BPDU information or have an incomplete or cyclic data graph. The finite advertisement lifetime, per-port cache, fixed propagation, shared timers and simultaneous endpoint link detection are simplifications. With an artificially high propagation delay or long path, relayed information can expire before reaching all bridges. There is no full convergence proof, malformed wire-frame handling or per-frame forwarding validation. The triangle experiment runner requires a connected final topology; disconnected components are checked directly in the simulator tests.

The Python and static harness tests originally ran in [Codex Cloud](../CLOUD.md). The OVS status, timing and connectivity tests in the mock suite exercise the Python harness with representative data, not the actual OVS data plane. The following separate Ubuntu VM runs supply runtime evidence.

## Ubuntu runtime validation

Recorded on 29 November 2026 at implementation revision [ae4bf95ebce9e65969d85a2f38d4e03debf6be0b](https://github.com/ng-gbao/ET4230-STP/commit/ae4bf95ebce9e65969d85a2f38d4e03debf6be0b). Environment: Ubuntu 26.04.1 LTS, Linux 7.0.0-43-generic, CPython 3.14.4, Mininet 2.3.0, OVS 3.7.1 (OVSDB schema 8.8.0), tcpdump 4.99.6. See [Ubuntu procedure](ubuntu.md).

- Python syntax checks and 78/78 pytest cases passed, including 33 independent graph oracle cases and 11 mock harness cases. Six triangle simulations produced connected, loop-free final forwarding graphs. The four regenerated JSON, CSV and SVG artifacts matched their committed references byte for byte.
- A single-switch Mininet smoke test received all six ping replies. Three OVS triangle cases ran with STP enabled and RSTP disabled. Their settled bridge IDs, root path costs, effective port roles/states and forwarding trees matched the specified expectations and the Python simulator. Failed interfaces were verified admin and carrier down.
- The shared-VM run used a process-local wrapper for scoped cleanup and suppression of host-wide Mininet sysctl writes. The recorded before/after infrastructure checks matched across 19 inspected categories, after excluding volatile fields. The repository implementation was unchanged.

| Scenario | Root / priority | Costs s1/s2/s3 | Forwarding / Blocking / Disabled | Final forwarding links | Python simulated time (s) | OVS sampled wall time (s) | Ping after convergence |
| --- | --- | --- | --- | --- | ---: | ---: | --- |
| Normal | s1 / 32768 | 0/19/19 | 5/1/0 | s1-s2, s1-s3 | 30.000 | 50.994 | 6/6 |
| Priority change | s3 / 4096 | 19/19/0 | 5/1/0 | s1-s3, s2-s3 | 30.000 | 30.521 | 6/6 |
| Link failure | s1 / 32768 | 0/19/38 | 4/0/2 | s1-s2, s2-s3 | 30.000 | 30.770 | 6/6 |

Port counts are for inter-switch ports only. The failed s1-s3 endpoints reported raw role `designated` and state `disabled`; the harness normalizes the effective role to `disabled`. OVS and the simulator report different time bases. The OVS harness starts the clock before switch startup or immediately before the requested change and records the first matching OVSDB sample in a match that holds at least four seconds. Polls are separated by a one-second sleep plus query time; the confirmation window and subsequent host-facing checks/pings are excluded. Python reports simulated time from the trigger to the final tracked change, excluding the stability observation window.

### Packet capture and discrepancies

A separate link-failure run on interface `s1-eth1` captured 94 complete frames (91 Configuration BPDUs and three TCN BPDUs). All were Classic STP protocol version 0, destination `01:80:c2:00:00:00`. TC and TCA flags were observed, including a TCN/acknowledgement pair after the failure request. The run measured 50.824 s baseline convergence, 30.572 s failure convergence and 6/6 post-convergence ping replies. These are additional observations, not replacements or statistical averages.

**Hello Time (source-level explanation).** OVSDB requested 2 s but effective `stp/show` and the configured advertisements reported 1 s. Of 91 Configuration BPDUs, 89 encoded Hello Time as `0x0100` (256 ticks at 1/256 second); two initial startup packets encoded `0x0200`. Across 88 configured s1 Configuration BPDUs, the median of 87 captured intervals was 1.002198 s. In matching OVS 3.7.1 source, [bridge_configure_stp](https://github.com/openvswitch/ovs/blob/v3.7.1/vswitchd/bridge.c) passes an explicitly configured Hello Time without the seconds-to-milliseconds conversion. The setter in [lib/stp.c](https://github.com/openvswitch/ovs/blob/v3.7.1/lib/stp.c) clamps the resulting 2 ms to 1000 ms. The default value is already 2000 ms. The matching Ubuntu package source was checked; the running binary was not traced. This explains the observed discrepancy at source level without modifying OVS.

**Startup convergence (partly explained).** Both startup observations were approximately 51 s, versus 30 simulated seconds. Recorded OVS forwarding ages show some root ports entering forwarding about 20 s later than s1 designated ports. Startup includes switch initialization and configuration changes, and the measurement is sampled. Expiration of earlier BPDU information (Max Age 20 s) followed by two 15 s Forward Delays is a plausible mechanism, not a verified event sequence. The exact cause remains unresolved because complete per-port startup histories are unavailable. Do not attribute the additional delay to the Hello Time discrepancy without evidence.

### Evidence availability and interpretation

The above runtime results are recorded in the project's final implementation context (30 November 2026). The raw files are retained in the separate local workspace `evidence/`: `python.log`, `ovs.log`, `ovs-results.json`, and `stp.pcap`. They are not included in this repository; obtain them from the project handoff or reproduce the lab. The committed `results/` files contain Python simulation results, not OVS runtime observations.

These runs validate settled behavior for the tested cases and sampled reachability after convergence. They do not measure OVS connectivity restoration time, transient loss or network-wide transient loop freedom, or establish full IEEE 802.1D conformance. The single-interface capture does not establish every notification origin or event elsewhere in the topology. The limited number of runtime runs does not support statistical performance claims.
