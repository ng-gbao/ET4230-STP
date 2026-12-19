# ET4230 Classic STP

The only lab configuration is experiments/five_switch.json. Both implementations read the same bridge IDs, port numbering and symmetric costs. Five bridges share eight links. OVS adds one host per bridge on port 5. No controller or external interface participates. Small synthetic graphs are confined to tests.

The discrete-event simulator runs six cases. OVS executes Classic STP independently for normal, priority_change and link_failure. Compare root, cost, role, state and active links after settling. Keep simulator time, OVS polling time and host reachability separate. Read docs/validation.md for measurement limits.

Run python python-simu/run.py --verify to build python-simu/output/. Reserve mininet-ovs/output/ for verified Ubuntu measurements. The Ubuntu harness has mock coverage. Runtime verification requires a local run following docs/ubuntu.md. Only use results tied to the tested checkout and matching configuration. Do not infer OVS timings or BPDU counts from simulator output.
