"""make capture · record what crosses one or more ports into captures/<NAME>.pcapng.

    make capture AT=ap1:eth1 NAME=2.2 X=reset-ap1     ap1 rejoins the controller while you capture its uplink
    make capture AT=ap1:eth2 NAME=3.3 X=rejoin-c1     c1 leaves STAFF and joins again, on its air port
    make capture AT=sw1:eth2 NAME=3.4 X=ping-c1       c1 pings web (its frames cross ap1's uplink to the controller)
    make capture AT=ap1:eth2 NAME=mine FOR=30s        30 seconds while you do things yourself

AT is one or more node:port pairs, comma separated (make ports lists every port you can capture).
The capturing is done by `containerlab capture`, from outside the nodes: like a tap on the cable.
X=reset-ap1 also copies the controller's DTLS key log to captures/<NAME>.keys, so Wireshark can decrypt the
CAPWAP join.
"""
import argparse
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import time

sys.path.insert(0, pathlib.Path(__file__).resolve().parent.as_posix())
import lab  # noqa: E402


def clab():
    """containerlab needs root to open the ports; in the dev container sudo needs no password."""
    return ["containerlab"] if os.geteuid() == 0 else ["sudo", "-n", "containerlab"]


def targets(at):
    """'ap1:eth1,sw1:eth1,eth2' → ['--target', 'ap1:eth1', '--target', 'sw1:eth1,eth2']"""
    by_node = {}
    for item in at.replace(" ", ",").split(","):
        if not item:
            continue
        if ":" not in item:
            if not by_node:
                sys.exit(f"AT={at}: write each port as node:port, like ap1:eth1")
            by_node[list(by_node)[-1]].append(item)
            continue
        node, port = item.split(":", 1)
        by_node.setdefault(node, []).append(port)
    out = []
    for node, ports in by_node.items():
        out += ["--target", f"{node}:{','.join(ports)}"]
    return out


def wait_for(test, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if test():
            return True
        time.sleep(1)
    return False


def action(x, name):
    """The traffic X= makes while the capture runs."""
    if x == "reset-ap1":
        print("  wlc1       ap name ap1 reset   (ap1 restarts, then finds and joins the controller again)", flush=True)
        lab.privileged("wlc1", "ap name ap1 reset")
        time.sleep(3)
        ok = wait_for(lambda: lab.aps().get("ap1", {}).get("state") == "Registered", 90)
        print("  wlc1       ap1 " + ("joined again" if ok else "hasn't joined again yet"), flush=True)
        time.sleep(3)
        if lab.keylog(lab.CAPTURES / f"{name}.keys"):
            print(f"  wlc1       copied the controller's DTLS key log to captures/{name}.keys", flush=True)
    elif x.startswith("rejoin-"):
        c = x.split("-", 1)[1]
        print(f"  {c:<10} capeos-client leave, then capeos-client join", flush=True)
        lab.sh(c, "capeos-client leave")
        time.sleep(2)
        lab.sh(c, "capeos-client join")
        code, _ = lab.sh(c, "capeos-client wait 40", timeout=50)
        print(f"  {c:<10} " + ("connected" if code == 0 else "not connected yet"), flush=True)
        time.sleep(2)
    elif x.startswith("ping-"):
        c = x.split("-", 1)[1]
        print(f"  {c:<10} ping -c 3 {lab.WEB}", flush=True)
        lab.sh(c, f"ping -c 3 -W 2 {lab.WEB}", timeout=20)
    else:
        sys.exit(f"X={x}: the traffic can be reset-ap1, rejoin-c1 (or c2, c3), or ping-c1 (or c2, c3)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--at", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--x", default="")
    ap.add_argument("--for", dest="duration", default="")
    a = ap.parse_args()

    lab.CAPTURES.mkdir(exist_ok=True)
    out = lab.CAPTURES / f"{a.name}.pcapng"
    tmp = lab.CAPTURES / f".{a.name}.raw.pcapng"
    duration = a.duration or ("" if a.x else "20s")
    cmd = clab() + ["capture", "-t", str(lab.TOPO), *targets(a.at), "-w", str(tmp)]
    if duration:
        cmd += ["--duration", duration]
    where = ", ".join(t for t in targets(a.at) if t != "--target")
    print(f"\n  capturing on {where}" + (f" for {duration}" if duration else "") + f"  →  captures/{out.name}\n",
          flush=True)

    proc = subprocess.Popen(cmd, stderr=subprocess.PIPE, text=True)
    if a.x:
        time.sleep(2)                         # let the capture open every port before the traffic starts
        if proc.poll() is not None:
            sys.exit("the capture didn't start:\n" + proc.stderr.read())
        action(a.x, a.name)
        time.sleep(1.5)
        proc.send_signal(signal.SIGINT)
    else:
        print("  do your thing now (in another terminal); Ctrl+C stops early\n", flush=True)
        try:
            proc.wait()
        except KeyboardInterrupt:
            proc.send_signal(signal.SIGINT)
    try:
        _, err = proc.communicate(timeout=20)
    except subprocess.TimeoutExpired:
        proc.kill()
        _, err = proc.communicate()
    if proc.returncode not in (0, -signal.SIGINT) or not tmp.exists():
        sys.exit("the capture failed:\n" + (err or "").strip())
    if os.geteuid() != 0:                     # containerlab ran as root: hand the file back to you
        subprocess.run(["sudo", "-n", "chown", f"{os.getuid()}:{os.getgid()}", str(tmp)], check=False)
    shutil.move(tmp, out)
    code, text, _ = lab.tshark("-r", out)
    n = len(text.splitlines())
    print(f"\n  saved {n} frames to captures/{out.name}")
    print("  open it in the Wireshark tab (make wireshark starts it), or read it here:  tshark -r captures/"
          f"{out.name}\n")


if __name__ == "__main__":
    main()
