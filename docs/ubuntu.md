# Mininet and Open vSwitch validation

Use an Ubuntu lab VM with Linux namespaces, veth support, Git, system Python 3.10+ and administrative access. The [recorded environment](../mininet-ovs/output/environment.txt) used Python 3.14.4, Open vSwitch 3.7.1 (DB schema 8.8.0), Mininet 2.3.0, tcpdump 4.99.6, libpcap 1.10.6 and OpenSSL 3.5.5. Keep physical interfaces out of the lab. Inspect the checkout before running it with sudo. The following installation and service commands are for provisioning a dedicated lab VM when prerequisites are missing. On an existing shared VM, use installed tools and avoid changing other services.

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

The completed original output is already stored in [mininet-ovs/output/](../mininet-ovs/output/). It is byte-identical to `/var/tmp/et4230.3YnSZ527/`. Verify it with:

```sh
(cd mininet-ovs/output && sha256sum -c checksums.sha256)
sha256sum -c python-simu/output/checksums.sha256
```

The original environment records revision `88f77ca5b52d418ed92c5b7ef8e5567dc0f913c6` and source hashes at execution time. The later maintenance revision adds `git --no-optional-locks` to the read-only status operation to avoid creating a root-owned Git index during privileged evidence collection. Keep the original environment and checksums intact. Operate Git as the regular repository owner. If permission errors occur, inspect `.git/index` ownership and correct only the affected project files with authorized administrative access; never run Git with sudo.

For an existing destination, compare with `diff -qr "$out" mininet-ovs/output` and independently verify both checksum sets before making any changes. Review packet scope, logs and screenshots for unrelated data or sensitive information. Preserve new runs separately until review. The [screenshots directory](../report-figures/screenshots/) contains the original PNG terminal and Wireshark images. Publish reviewed files using ordinary Git commands. Use [technical validation](validation.md) for measurement definitions and expected final results.

For a single diagnostic run use sudo /usr/bin/python3 mininet-ovs/validate_stp.py normal --output /tmp/ovs-validation.json in the lab VM. The batch script is preferred for evidence.
