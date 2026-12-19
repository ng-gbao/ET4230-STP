# ET4230 – Spanning Tree Protocol

This project studies loop prevention in Layer 2 networks using Classic Spanning Tree Protocol (STP). It combines two independent implementations:

- A custom distributed, discrete-event Python simulator that models BPDU exchange, bridge and port elections, and convergence in simulated milliseconds.
- A Mininet + Open vSwitch (OVS) lab that executes Classic STP using OVS and the Linux networking stack, verifies settled states and host reachability, and captures real BPDUs.

See [Ubuntu instructions](docs/ubuntu.md) for runtime evidence collection. Python results and mocked harness tests are available below.

## Reproduce the simulation

Use Python 3.10+ with Cairo and DejaVu Sans installed for PNG output.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python python-simu/run.py
```

Run `python -m pytest -q` for tests alone. Use `python python-simu/run.py --verify` to regenerate the simulation, run tests and refresh the JUnit report and checksums. For a comparison without touching tracked files, use `python python-simu/run.py --output /tmp/stp-results`.

Inspect [summary](python-simu/output/summary.csv), [ports](python-simu/output/ports.csv), [events](python-simu/output/timeline.csv) and [snapshots](python-simu/output/summary.json). Check the committed files before regeneration with `sha256sum -c python-simu/output/checksums.sha256`. PNG bytes depend on the rendering environment.

## Experiments

[Configuration](experiments/five_switch.json) defines s1–s2, s1–s3, s2–s3, s2–s4, s2–s5, s3–s4, s3–s5 and s4–s5. Cost is 19 per link. All priorities start at 32768. Python uses 10 ms propagation, 2 s Hello, 20 s Max Age and 15 s Forward Delay. Dynamic events occur after a 90 s baseline.

| Scenario | Input | Root | Control (ms) | Convergence (s) | Forwarding / blocking / disabled |
|---|---|---|---:|---:|---|
| normal | Startup | s1 | 30 | 30.000 | 12 / 4 / 0 |
| priority_change | s3 priority 4096 | s3 | 20 | 30.010 | 12 / 4 / 0 |
| link_failure | s1–s2 down | s1 | 30 | 30.010 | 11 / 3 / 2 |
| blocked_link_failure | s4–s5 down | s1 | 0 | 0 | 11 / 3 / 2 |
| higher_path_cost | s1–s2 cost 100 | s1 | 30 | 30.000 | 12 / 4 / 0 |
| short_forward_delay | Forward Delay 12 s | s1 | 30 | 24.000 | 12 / 4 / 0 |

Each settled tree has four active edges. With equal costs, s4 and s5 select s2 over s3 by sender Bridge ID. Losing s1–s2 moves their paths to s3. Losing s4–s5 leaves the forwarding tree connected.

![Settled trees and port events](python-simu/output/trees.svg)

![Simulation comparison](python-simu/output/comparison.png)

## How the simulation works

- `python-simu/simulator.py` maintains independent bridge and port state. A priority queue delivers BPDUs and timer expirations in timestamp order, breaking equal-time ties by insertion order. There is no global spanning-tree computation.
- Every bridge starts with its own Bridge ID as root. Bridge IDs compare by priority, then numerically by MAC address. Root Port candidates compare by advertised root ID, advertised root path cost plus local ingress cost, sender Bridge ID, sender port number, then local port number.
- Each remaining active port compares its own outgoing vector to the most recent live vector received from its peer. A lower outgoing vector wins Designated Port. A losing non-root port becomes alternate and blocks.
- Designated ports transmit configuration BPDUs at the hello interval and on relevant changes. BPDUs take a configured time to arrive, and the received vector expires if it stops being refreshed. Root and Designated ports entering the active set wait through listening and learning before forwarding.
- Link-down events disable both ends, discard stored BPDUs on those ports and invalidate BPDUs already in flight. A restored link starts with fresh port state and timers. The forwarding graph includes a link when both of its endpoints forward, and checks that the graph is connected and acyclic, counting parallel links separately.

### Simplifications relative to IEEE 802.1D

This is an instructional model of classic STP. It uses point-to-point Ethernet links, symmetric integer path costs, fixed link delay, deterministic event ordering, a common port priority, and a zero system-ID extension. It restricts bridge priorities to multiples of 4096. It represents BPDUs as in-memory records and stores the most recent valid advertisement per peer. Designated ports send periodic and triggered advertisements, and relays inherit a fixed expiry timestamp from the originating root. This approximates, rather than implements, the wire protocol's message-age, timer advertisement, superior/inferior reception and transmit hold rules. The model assumes one shared timer configuration and instantaneous, simultaneous local link-state detection in both directions.

The listening and learning states represent timers. Frame forwarding, MAC learning and aging, TCN/TCA messages, VLANs, shared LAN segments, and RSTP are outside the model. Connectivity is a graph calculation. The tests assert final loop freedom and examine selected transitions. They do not establish transient loop freedom for arbitrary topologies or full IEEE conformance.

## Verification methodology

The pytest suite checks bridge and port elections, tie-breaking, BPDU expiry, equal-time event ordering, port transitions and topology changes. It covers isolated and disconnected bridges, pairs, triangles, square and chorded rings, a complete mesh and parallel links. A test-only shortest-path oracle independently computes the minimum Bridge ID per physical component, root costs, eligible Root Ports and Designated Port winners. The tests compare all settled bridge and port decisions and require exactly one forwarding tree per component.

Seeds 4230 through 4234 build rings of four through eight bridges with seeded extra links and a mix of equal and unequal costs. Each seed exercises startup, priority reduction and restoration, forwarding-link failure, blocked-link failure, and a sequence of flaps, partition and rejoin. Every settled checkpoint is compared with the oracle. Pytest also compares output schemas and tests the Ubuntu harness with mocked Mininet and OVSDB. [Technical audit](docs/validation.md)

