# Ubuntu Mininet and Open vSwitch lab

Use a dedicated VM with administrative access and network namespace and veth support. The lab creates OVS bridges named `s1`, `s2` and `s3` and stops the network on exit. Its validation output describes a real OVS run, independent of the Python simulation artifacts. The original procedure targeted Ubuntu 24.04 LTS. Runtime validation was completed on Ubuntu 26.04.1 LTS, kernel 7.0.0-43-generic, x86_64, CPython 3.14.4, Mininet 2.3.0, OVS 3.7.1 (OVSDB schema 8.8.0) and tcpdump 4.99.6. Codex Cloud validation used mocks and CLI/syntax checks; see [validation results](validation.md).

## Prepare the VMware guest

Use a dedicated VMware Workstation or Fusion Ubuntu VM for the guest architecture. A NAT adapter is sufficient for package downloads and GitHub access; a bridged adapter also works. Mininet uses guest-local veth pairs. Do not connect the experimental topology to an external or physical network interface. In the guest, confirm the OS release and test veth creation inside an ephemeral network namespace:

```sh
cat /etc/os-release
sudo unshare --net sh -ec 'ip link add stp-probe0 type veth peer name stp-probe1; ip link show stp-probe0'
git clone https://github.com/ng-gbao/ET4230-STP.git
cd ET4230-STP
```

Check out the revision you want to validate and record `git rev-parse HEAD`. Check that the lab bridge names (`s1`, `s2`, `s3`) and their interface names do not conflict with existing resources. The commands below target a dedicated lab VM. The recorded run on a shared VM used a process-local wrapper to suppress Mininet's host-wide sysctl writes and scope cleanup to its own topology; this wrapper is not part of the repository. Do not run the unmodified procedure on a shared environment without accounting for those effects.

## Install and run

Enable the Ubuntu Universe repository if `mininet` is unavailable from APT. From the repository root:

```sh
sudo apt-get update
sudo apt-get install -y mininet openvswitch-switch net-tools iputils-ping tcpdump
sudo systemctl enable --now openvswitch-switch
sudo ovs-vsctl show
sudo /usr/bin/python3 -c 'import mininet'
dpkg-query -W mininet openvswitch-switch
sudo /usr/bin/python3 ubuntu/validate_stp.py all --output /tmp/et4230-ovs-validation.json
python3 -m json.tool /tmp/et4230-ovs-validation.json
```

Choose `normal`, `priority_change` or `link_failure` in place of `all` to run a single case. The harness takes the topology and costs from `experiments/triangle.json`. It enables classic STP, disables RSTP, sets bridge priorities and port costs, and attaches one host per bridge. For the priority or link change it verifies the baseline, then lowers the priority of s3 or brings down both ends of s1–s3. The failure case requires both interfaces to report admin and carrier down. Each case requires the expected bridge IDs, root ID, path costs and inter-switch port roles and states for at least four seconds. The harness then waits for host-facing ports to forward and checks ping between hosts. The JSON file is written after all selected scenarios pass. Use separate invocations if independent per-case output files are needed. The simulator virtual environment is not required for this system-Python harness.

Calls to OVSDB have bounded command timeouts. If a scenario times out, save the diagnostic output and inspect `sudo journalctl -u openvswitch-switch -u ovs-vswitchd -u ovsdb-server`. Before rerunning, check `sudo ovs-vsctl show` for leftover bridges. Avoid broad cleanup on a shared VM. Use `sudo mn -c` only in a dedicated lab VM when an interrupted Mininet run left stale devices; otherwise remove only resources owned by the lab after verifying their identity.

To inspect the device while a scenario runs:

```sh
sudo ovs-vsctl --columns=name,stp_enable,rstp_enable,status list Bridge
sudo ovs-vsctl --columns=name,other_config,status list Port
sudo ovs-vsctl --columns=name,admin_state,link_state list Interface
sudo ovs-vsctl get Bridge s1 status:stp_designated_root
sudo ovs-vsctl get Port s3-eth2 status:stp_state
```

The expected OVS root IDs are `8000.020000000001` in the normal and failed-link cases, and `1000.020000000003` after the priority change. OVS prints the priority portion in hexadecimal. For active inter-switch ports, `status:stp_role` reports the role and `status:stp_state` reports the forwarding state.

The wall-clock time starts before Mininet starts its switches for the normal case and immediately before the requested change for the other cases. It ends at the first poll of the final successful four-second match. Polling happens at roughly one-second intervals. Host-facing checks and ping occur after the measured interval. Compare root, costs and final roles with the simulation, and report Ubuntu timing and packet evidence alongside the machine and package versions.

## Capture BPDUs

In a second VM terminal, wait for the inter-switch interface and start capture while the lab is running:

```sh
until ip link show dev s1-eth1 >/dev/null 2>&1; do sleep 0.25; done
sudo tcpdump -i s1-eth1 -s 0 -U -w /tmp/et4230-stp.pcap 'ether dst 01:80:c2:00:00:00'
```

For this capture run one scenario at a time, for example `link_failure`. The s1–s2 link carrying `s1-eth1` stays up when s1–s3 is disabled. Stop tcpdump with Ctrl+C before starting another scenario, as Mininet recreates interfaces. To inspect the capture:

```sh
sudo tcpdump -nn -e -vv -r /tmp/et4230-stp.pcap
```

In Wireshark, open the capture and apply the display filter `stp`. Inspect Root Identifier, Root Path Cost, Bridge Identifier, Port Identifier and timer values, and compare them with the OVS status observed during the same run. TCN BPDUs do not contain the Configuration BPDU timer fields. A capture on one interface does not establish all network-wide events.

For the tested OVS 3.7.1, the requested Hello Time of 2 s differed from the observed effective and on-wire value of 1 s. Record both values rather than assuming equality. See [the recorded measurements and source-level investigation](validation.md#ubuntu-runtime-validation) for the evidence and limitations.
