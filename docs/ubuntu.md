# Mininet and Open vSwitch validation

Use an Ubuntu lab VM with Linux namespaces, veth support, Git, system Python 3.10+ and administrative access. Keep physical interfaces out of the lab. Inspect the checkout before running it with sudo.

```sh
sudo apt-get install -y mininet openvswitch-switch net-tools iputils-ping tcpdump git
sudo systemctl enable --now openvswitch-switch
sudo bash mininet-ovs/run_all.sh 3
```

Run from the repository root. The argument is the repetition count (default 3). Each repetition builds fresh networks for normal, priority_change and link_failure. A separate link_failure run records BPDUs on s1-eth2 (s1–s3), which remains up. Capture uses tcpdump with destination 01:80:c2:00:00:00. Open stp.pcap in Wireshark with the stp filter. Compare BPDU timestamps with started_epoch_s, an approximate epoch conversion of the monotonic trigger. Check actual timer fields on the wire.

The driver checks prerequisites and serializes its own runs. The harness rejects occupied lab names, suppresses Mininet's process-local fixLimits hook and calls net.stop() on exit. Do not use global mn -c on a shared VM. Other Mininet startup effects depend on the installed version. Prefer an isolated guest. On failure, check the last log and inspect ovs-vsctl show before removing any lab resources.

The driver prints a private /var/tmp/et4230.* directory and returns ownership to the sudo caller. It contains environment.txt, run-N.json and logs, capture.json and log, stp.pcap, CSV summaries, samples, port states, statistics and checksums.sha256. Failures stop collection. Preserve partial logs separately. Validate checksums in the output directory with sha256sum -c checksums.sha256. Review logs and packet scope before publishing. After review, copy the complete verified directory from the repository root as the regular user. Replace the example path with the directory printed after Completed. The command refuses to overwrite an existing evidence folder.

```sh
out=/var/tmp/et4230.XXXXXXXX
(cd "$out" && sha256sum -c checksums.sha256) && mkdir mininet-ovs/output && cp -a "$out/." mininet-ovs/output/
```

For a single diagnostic run use sudo /usr/bin/python3 mininet-ovs/validate_stp.py normal --output /tmp/ovs-validation.json in the lab VM. The batch script is preferred for evidence.
