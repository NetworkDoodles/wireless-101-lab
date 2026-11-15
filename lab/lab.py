"""Helpers the capture, checker, solve and status scripts share: run a command on a lab node, configure the
controller or the switch, read a client's or an access point's state, and read a capture with tshark."""
import json
import os
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOPO = ROOT / "lab" / "topology.clab.yml"
CAPTURES = ROOT / "captures"
STATE = ROOT / "lab" / ".state"   # what make break did, for the checker (never committed)
SHARK = "nd-shark:1"
NETWORK = ["wlc1", "sw1"]         # CapeOS: the controller (Beacon) and the switch (Bolt), an IOS-style CLI
APS = ["ap1", "ap2"]              # CapeOS lab access points: no CLI, the controller shows them
CLIENTS = ["c1", "c2", "c3"]      # CapeOS lab wireless clients: capeos-client status
HOSTS = ["web"]
ALL = NETWORK + APS + CLIENTS + HOSTS
WEB = "10.10.50.10"
AP_MAC = {"ap1": "0e01.0000.0001", "ap2": "0e01.0000.0002"}
CLIENT_MAC = {"c1": "0a00.0000.00c1", "c2": "0a00.0000.00c2", "c3": "0a00.0000.00c3"}
PASSPHRASE = "orange-kite-river"  # the STAFF passphrase the staff laptops have (a published lab example)


def sh(node, cmd, timeout=30):
    """Run a shell command on a node; return (exit code, output)."""
    try:
        p = subprocess.run(["docker", "exec", node, "sh", "-c", cmd], capture_output=True, text=True,
                           timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    except OSError as e:
        return 127, str(e)


def show(node, cmd, timeout=20):
    """Run a CLI command on the controller or the switch; return its output ('' if it can't)."""
    try:
        p = subprocess.run(["docker", "exec", "-i", node, "capeos-cli", "-c", cmd], capture_output=True,
                           text=True, timeout=timeout)
        return p.stdout.strip() if p.returncode == 0 else ""
    except (subprocess.TimeoutExpired, OSError):
        return ""


def config(node, *lines):
    """Type configuration commands, as you would: configure terminal ... end."""
    text = "\n".join(["configure terminal", *lines, "end", ""])
    p = subprocess.run(["docker", "exec", "-i", node, "capeos-cli"], input=text, capture_output=True, text=True,
                       timeout=30)
    return p.stdout


def privileged(node, line):
    """One privileged EXEC command (like `ap name ap1 reset`)."""
    p = subprocess.run(["docker", "exec", "-i", node, "capeos-cli"], input=line + "\n", capture_output=True,
                       text=True, timeout=30)
    return p.stdout


def running(node):
    p = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", node], capture_output=True, text=True)
    return p.stdout.strip() == "true"


READY = {"wlc1": "/run/capeos/ready", "sw1": "/run/capeos/ready", "ap1": "/run/capeos-ap/ready",
         "ap2": "/run/capeos-ap/ready", "c1": "/run/capeos-client/ready", "c2": "/run/capeos-client/ready",
         "c3": "/run/capeos-client/ready"}


def ready(node):
    if not running(node):
        return False
    return node not in READY or sh(node, f"test -e {READY[node]}")[0] == 0


def client(node):
    """A client's state, from capeos-client status --json: state, ssid, address, bssid, band, last_failure ..."""
    code, out = sh(node, "capeos-client status --json")
    try:
        return json.loads(out) if code == 0 else {}
    except ValueError:
        return {}


def ap_state(node):
    """An access point's own state file: its address, air ports and clients."""
    code, out = sh(node, "cat /run/capeos-ap/state.json")
    try:
        return json.loads(out) if code == 0 else {}
    except ValueError:
        return {}


def aps():
    """The controller's view of its access points: {name: {'ip':..., 'state':..., 'mac':...}} from show ap summary."""
    out = show("wlc1", "show ap summary")
    rows = {}
    for line in out.splitlines():
        w = line.split()
        if len(w) >= 8 and re.fullmatch(r"[0-9a-f]{4}\.[0-9a-f]{4}\.[0-9a-f]{4}", w[3]):
            rows[w[0]] = {"model": w[2], "mac": w[3], "radio_mac": w[4], "ip": w[7] if len(w) > 7 else "",
                          "state": w[8] if len(w) > 8 else ""}
    return rows


def ap_tags():
    """{ap name: (site tag, policy tag, rf tag, source)} from show ap tag summary."""
    out = show("wlc1", "show ap tag summary")
    rows = {}
    for line in out.splitlines():
        w = line.split()
        if len(w) >= 7 and re.fullmatch(r"[0-9a-f]{4}\.[0-9a-f]{4}\.[0-9a-f]{4}", w[1]):
            rows[w[0]] = (w[2], w[3], w[4], w[-1])
    return rows


def wireless_clients():
    """{client MAC: {'ap':..., 'wlan_id':..., 'state':..., 'protocol':...}} from show wireless client summary."""
    out = show("wlc1", "show wireless client summary")
    rows = {}
    for line in out.splitlines():
        w = line.split()
        if len(w) >= 6 and re.fullmatch(r"[0-9a-f]{4}\.[0-9a-f]{4}\.[0-9a-f]{4}", w[0]):
            rows[w[0]] = {"ap": w[1], "wlan_id": w[3], "state": w[4], "protocol": w[5]}
    return rows


def mac_ports():
    """{MAC (aaaa.bbbb.cccc): (VLAN, port)} from sw1's MAC address table."""
    out = show("sw1", "show mac address-table")
    table = {}
    for line in out.splitlines():
        w = line.split()
        if len(w) >= 4 and w[0].isdigit() and re.fullmatch(r"[0-9a-f]{4}\.[0-9a-f]{4}\.[0-9a-f]{4}", w[1]):
            table[w[1]] = (int(w[0]), w[3])
    return table


def pings(node, target, count=2):
    return sh(node, f"ping -c {count} -W 2 {target}", timeout=20)[0] == 0


def logging(node="wlc1"):
    return show(node, "show logging")


def keylog(dest):
    """Copy the controller's DTLS key log (flash:capwap-keylog.txt, readable by root only) to dest."""
    dest = pathlib.Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp")
    subprocess.run(["docker", "cp", "wlc1:/flash/capwap-keylog.txt", str(tmp)], capture_output=True)
    if tmp.exists():
        tmp.replace(dest)
        return True
    return False


# ── tshark, from the lab's tool image (tshark 4.6, plus the lab's air-link dissector) ────────────────────
def tshark(*args, timeout=60):
    """Run tshark on files in this repo; return (exit code, stdout, stderr)."""
    uid = f"{os.getuid()}:{os.getgid()}"
    cmd = ["docker", "run", "--rm", "-i", "-u", uid, "-v", f"{ROOT}:{ROOT}", "-w", str(ROOT), SHARK, *map(str, args)]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "tshark timed out"


def fields(pcap, display_filter, *names, extra=()):
    """One row per packet that matches display_filter: the named fields, tab-separated."""
    args = ["-r", pcap, *extra, "-Y", display_filter, "-T", "fields"]
    for n in names:
        args += ["-e", n]
    code, out, err = tshark(*args)
    return [line.split("\t") for line in out.splitlines() if line.strip()]
