# ET4230-STP Project Context

## Objective and architecture

Validate how Classic Spanning Tree Protocol (STP) prevents Layer 2 loops. The Python discrete-event simulator models BPDU exchange, elections, and port transitions. A graph oracle verifies settled forwarding trees. The Ubuntu harness independently exercises Classic STP on Open vSwitch (OVS) using Mininet host namespaces and Linux veth links.

**Final status (2026-11-30): implementation and runtime validation are complete within the current project scope.** The final consistency check confirmed the recorded revision, clean repository working tree, four evidence files, experimental results, BPDU findings and local evidence references. The Hello Time source-level explanation is preserved; the exact startup convergence mechanism remains **UNRESOLVED**. No further work is required within this scope; full IEEE 802.1D compliance and transient loop freedom remain unverified.

## Environment and revision

| Item | Verified baseline |
| --- | --- |
| Repository | `~/ET4230/ET4230-STP/`, branch `main`, commit `ae4bf95ebce9e65969d85a2f38d4e03debf6be0b` |
| VM | Ubuntu 26.04.1 LTS, Linux 7.0.0-43-generic, x86_64, 5.2 GiB RAM |
| Python | CPython 3.14.4. The simulator uses `.venv/`. APT Mininet uses `/usr/bin/python3`. |
| Runtime tooling | Mininet 2.3.0, OVS 3.7.1, OVSDB schema 8.8.0, tcpdump 4.99.6 |

## Verified milestones

- **Environment — PASS.** APT installed five missing packages and 12 required dependencies, with zero upgrades or removals. OVS services and OVSDB responded, and Mininet imported under system Python. [Setup and package evidence](evidence/python.log)
- **Python validation — PASS.** The pinned CI dependencies installed on Python 3.14.4. Syntax checks and 78/78 tests passed in 0.50 s, including 33 graph oracle and 11 mock harness tests. Six triangle cases produced connected, loop-free final forwarding graphs. The four generated artifacts matched the committed references byte for byte. [Python evidence and JUnit XML](evidence/python.log) · [CI workflow](ET4230-STP/.github/workflows/ci.yml) · [Committed simulator results](ET4230-STP/results/summary.json)
- **Mininet and OVS runtime — PASS.** The isolated smoke test received 6/6 replies. All three triangle cases ran with Classic STP enabled and RSTP disabled. Lab resources were removed, and before/after snapshots matched across 19 inspected infrastructure categories, including interfaces, routing, DNS, firewall, Docker, sysctls and OVS resources. [OVS execution log](evidence/ovs.log)

## Runtime measurements

Bridge IDs, root path costs, effective inter-switch port roles and states, and final forwarding trees matched the simulator and the expected outcomes for the three cases. F/B/D gives inter-switch forwarding, blocking and disabled port counts. Every case received 6/6 post-convergence ping replies.

| Scenario | Root / priority | Costs s1/s2/s3 | F/B/D | Forwarding links | Python simulated | OVS sampled wall clock |
| --- | --- | --- | --- | --- | ---: | ---: |
| Normal | s1 / 32768 | 0/19/19 | 5/1/0 | s1–s2, s1–s3 | 30.000 s | 50.994 s |
| Priority change | s3 / 4096 | 19/19/0 | 5/1/0 | s1–s3, s2–s3 | 30.000 s | 30.521 s |
| Link failure | s1 / 32768 | 0/19/38 | 4/0/2 | s1–s2, s2–s3 | 30.000 s | 30.770 s |

Both failed-link endpoints, `s1-eth2` and `s3-eth1`, were admin and carrier down. OVSDB reported raw role `designated` and state `disabled` on both. The harness records their effective role as `disabled`. Active ports used `root`, `designated` and `alternate`. [Runtime measurements](evidence/ovs-results.json) · [Raw OVSDB observations](evidence/ovs.log)

## Technical decisions and limits

The runtime wrapper scoped Mininet cleanup to its own topology and suppressed host-wide sysctl writes. The harness measures elapsed time from switch startup or the requested change to the first OVSDB poll of a match that lasts at least four seconds. It sleeps one second between polls. The confirmation window and later pings are outside the convergence measurement.

The results cover settled states and post-convergence reachability. Connectivity restoration time, transient loss, transient loop freedom and full IEEE 802.1D compliance remain unverified. [Harness and timing](ET4230-STP/ubuntu/validate_stp.py) · [Validation methodology](ET4230-STP/docs/validation.md)

## Evidence and limitations

- [python.log](evidence/python.log) preserves environment, setup, revision, test output, JUnit XML, historical reporting and the artifact comparison.
- [ovs.log](evidence/ovs.log) preserves runtime commands, raw observations, diagnostics, cleanup and infrastructure checks.
- [ovs-results.json](evidence/ovs-results.json) preserves all three scenario records, source checksums, the tested revision and timing definitions.
- **BPDU capture — PASS, with timer discrepancy.** One isolated `link_failure` run on 2026-11-29 captured 94 complete frames (6,323 bytes) on `s1-eth1`, from 23:30:35.960912 to 23:32:04.425061 +0700. Tcpdump was listening before switch startup and stopped after convergence and ping, before teardown. [Capture](evidence/stp.pcap) · [Full decode and comparison](evidence/ovs.log)
- All packets used destination `01:80:c2:00:00:00`, protocol ID `0x0000`, version 0: 91 Classic STP Configuration BPDUs (`0x00`) and three TCNs (`0x80`). No RSTP version 2/type `0x02` appeared; OVS had STP enabled and RSTP disabled. TC and TC+TCA flags appeared, including one TCN/acknowledgement pair after the failure request. TC was already active before failure, so a flag alone does not distinguish failure from startup changes.
- Configured s1 advertisements matched OVS and topology: root and bridge ID `8000.020000000001`, cost 0, port `0x8001` (128.1), Message Age 0 s, Max Age 20 s and Forward Delay 15 s. **Hello Time was 1 s on wire and in effective `stp/show`, despite OVSDB requesting 2 s; the source-level cause is verified below.** Startup packets also showed temporary IDs/port numbers, Hello Time 2 s and one transient s2 cost of 2 with Message Age 1/256 s; these preceded baseline verification.
- The new run verified baseline in 50.824 s and link-failure convergence in 30.572 s, with 6/6 ping replies. Final OVS costs were 0/19/38 and both failed endpoints were admin/carrier down. These measurements were appended under `bpdu_capture_runs` in `ovs-results.json`; the earlier measurements remain intact. The s1 cost advertised on this interface does not directly verify s3's cost on wire.
- Scoped `net.stop` cleanup succeeded. All 19 inspected infrastructure categories matched after excluding volatile fields. An initial wrapper assertion flagged iptables chain counters; offline comparison of the preserved snapshots confirmed unchanged rules/policies. Docker resources/configuration, external network configuration and inspected sysctls matched. No experiment rerun, implementation changes or additional files beyond the requested PCAP.
- **UNRESOLVED — Capture limits:** this single-interface capture does not prove completeness, notification origins, every BPDU/event on other ports, transient loop freedom, connectivity restoration time or full IEEE compliance. Tcpdump reported 94 captured, 95 received by filter and zero kernel drops.

## Discrepancy investigation (existing evidence only)

- **VERIFIED — Hello Time encoding and intervals.** OVSDB requests 2 s; effective `stp/show` reports 1 s. Of 91 Configuration BPDUs, 89 encode Hello Time as big-endian `01 00` (256/256 = 1 s); two initial startup packets encode `02 00` (512/256 = 2 s). The three TCN BPDUs have no timer fields. Across 88 configured s1 Configuration packets, 87 captured intervals have median 1.002198 s and range 1.000484–1.099947 s. This is an effective timer difference, not display rounding.
- **VERIFIED — Source-level units omission.** In [OVS v3.7.1 bridge_configure_stp](https://github.com/openvswitch/ovs/blob/v3.7.1/vswitchd/bridge.c), explicit Hello Time is passed without converting seconds to milliseconds. `ofproto-dpif` forwards it to `stp_set_hello_time`; `lib/stp.c` clamps 2 ms to 1000 ms, converts to 256 STP ticks and transmits `0x0100`. Max Age/Forward Delay are converted correctly. The default Hello value is already 2000 ms. The matching Ubuntu 3.7.1-2 source archives confirm this code path; their hashes match the package descriptor, and the Debian archive contains no patches. **UNRESOLVED:** installed-binary execution was not traced.
- **VERIFIED — Timing definitions differ.** OVS normal 50.994 s includes `net.start` and subsequent configuration, then ends at the first matching poll; the simulator's 30.000 s is its last event, after 15 s listening and 15 s learning. Neither OVS's 4 s confirmation nor the simulator's 20 s stability validation is added to those reported times. Poll sleep, command execution and OVS publication introduce sampling delay; their exact contributions were not recorded.
- **VERIFIED — Late forwarding is visible.** Original normal snapshot: s2 root port `s2-eth1` forwarding age 4 s versus 24 s on s1 designated ports; s3 root-port age was 22 s. Capture-run baseline 50.824 s: both non-root root ports had forwarding age 4 s versus 24 s on s1 ports. Thus some forwarding transitions lagged by about 20 s. Startup temporary IDs/port numbers and cost 2 preceded configured cost 19; notification times alone do not identify port transitions.
- **HYPOTHESIS — Additional expiry/transition delay.** Startup reconfiguration may leave earlier information until Max Age (20 s), followed by two 15 s Forward Delays, consistent with approximately 50 s. The source permits that mechanism; the actual per-port expiry/restart sequence is **UNRESOLVED**. Full startup state histories are absent, and the PCAP covers one interface. Startup overhead alone, slow root election and the 1 s Hello Time are not established explanations for the extra 20 s.
- **VERIFIED — Preservation and remaining work.** This investigation ran no experiments and changed only this context and appended findings to `ovs.log`. Measurements and implementations remain intact. Further runtime work requires approval; a full startup transition trace would be needed to resolve the delay mechanism.

Maintain this English context and the flat evidence directory. Prefer existing tools and scoped changes. Preserve unique measurements and require approval before deleting original evidence.
