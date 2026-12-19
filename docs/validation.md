# Validation

The six scenarios are checked against independent shortest paths and exact port roles. The first three are also compared to the Ubuntu harness expectations in tests/advanced/test_topologies.py. tests/advanced/test_measurements.py reconstructs connectivity at each event timestamp. See evidence/python.log and evidence/pytest.xml for the run.

Control convergence uses the final bridge ID, root selection or port role event relative to the trigger. Port convergence uses the final state transition. Their maximum gives simulated convergence. A zero can mean an event at the trigger or no later change. Restoration starts at the trigger and ends at the start of the last uninterrupted connected interval. Equal-time transitions are grouped. The final Max Age stability window is excluded.

OVS polls tables sequentially, waits one second between rounds and requires matching samples spanning at least four seconds within a 90 s deadline. Timing ends at the first matching sample of the accepted sequence. Startup includes net.start and configuration. Changes use the moment before the command. Five host ports must forward before pingAll checks 20 directed pairs. These probes establish post-convergence reachability only. Failed links require both endpoints administratively and operationally down. Runtime measurements require [Ubuntu](ubuntu.md).

## Independent oracle

The oracle lives in `tests/advanced/test_topologies.py`. Given the input graph and its down links, Floyd–Warshall finds distances within each component. The oracle selects the component’s lowest Bridge ID and restricts each non-root bridge’s parent candidates to links on a minimum-cost path. Among those it checks the documented sender and port tie-breakers. Each link’s designated endpoint is independently selected using its endpoint costs and Bridge IDs. The oracle checks selected parents, root IDs and costs, port roles, exact forwarding-edge sets, component reachability and a forest edge count of *bridges − components*. This graph computation runs only in the tests.

Eight fixed test configurations cover a single bridge, two bridges, triangle, square, chorded square, full mesh, weighted parallel links and disconnected components including an isolated bridge. Each of five scenario configurations is also run with seeds 4230–4234. Each seed uses an isolated Python `Random` instance, a base cycle, seeded additional edges and 4–8 bridges. Odd seeds use equal costs and even seeds sample from 4, 19 and 38. Tests allow at least one Max Age without a tracked state change before evaluating each checkpoint.

## Limits of the evidence

The oracle tests settled outcomes on small topologies. In between checkpoints the simulator can briefly use outdated BPDU information or have an incomplete or cyclic data graph. The finite advertisement lifetime, per-port cache, fixed propagation, shared timers and simultaneous endpoint link detection are simplifications. With an artificially high propagation delay or long path, relayed information can expire before reaching all bridges. There is no full convergence proof, malformed wire-frame handling or per-frame forwarding validation. The experiment runner requires a connected final topology; disconnected components are checked directly in the simulator tests.

