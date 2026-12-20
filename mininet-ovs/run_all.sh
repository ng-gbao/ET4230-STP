#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if (( EUID != 0 )); then echo 'Run sudo bash mininet-ovs/run_all.sh' >&2; exit 1; fi
umask 077
export LC_ALL=C
for cmd in ovs-vsctl tcpdump ping ip git flock sha256sum mn; do command -v "$cmd" >/dev/null; done
exec 9>/run/lock/et4230-stp.lock
flock -n 9 || exit 1
/usr/bin/python3 -c 'import mininet.net, mininet.node'
ovs-vsctl --timeout=5 list-br >/dev/null
repeats=${1:-3}
[[ $repeats =~ ^[1-9][0-9]?$ ]] || exit 2
out=$(mktemp -d /var/tmp/et4230.XXXXXXXX)
echo "Output: $out"
finish() {
    if [[ -n ${SUDO_UID:-} ]]; then chown -R "$SUDO_UID:$SUDO_GID" "$out"; fi
}
trap finish EXIT
{
    date -u
    git -c safe.directory="$PWD" rev-parse HEAD
    git --no-optional-locks -c safe.directory="$PWD" status --short -- mininet-ovs experiments
    /usr/bin/python3 -V
    ovs-vsctl --version
    mn --version
    tcpdump --version
    sha256sum experiments/five_switch.json mininet-ovs/*.py mininet-ovs/run_all.sh
} >"$out/environment.txt" 2>&1
for ((i=1;i<=repeats;i++)); do
    echo "Run $i/$repeats"
    /usr/bin/python3 mininet-ovs/validate_stp.py all --output "$out/run-$i.json" 2>&1 | tee "$out/run-$i.log"
done
/usr/bin/python3 mininet-ovs/validate_stp.py link_failure --capture "$out/stp.pcap" --output "$out/capture.json" 2>&1 | tee "$out/capture.log"
/usr/bin/python3 mininet-ovs/export_ovs.py "$out"
(cd "$out" && sha256sum *.json *.csv *.log *.txt *.pcap >checksums.sha256)
echo "Completed: $out"
