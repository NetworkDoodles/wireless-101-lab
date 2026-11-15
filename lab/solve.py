"""make solve T=1.2 · make break T=1.3

solve: stuck, or skipped a task? This does the task for you on the running network, the same way the guide's
solution does, and fills in that task's answers file. It prints every command it runs, so you can read them.

break: sets up a task's problem on purpose (tasks 1.3, 2.3, 3.2 and 4.1 have one). Some pick one of several
faults at random; what was picked is kept in lab/.state for the checker, and isn't shown.
"""
import json
import os
import pathlib
import random
import re
import subprocess
import sys
import time

sys.path.insert(0, pathlib.Path(__file__).resolve().parent.as_posix())
import lab  # noqa: E402

ANSWERS = lab.ROOT / "answers"


def say(where, cmd):
    print(f"  {where:<10} {cmd}")


def configure(node, *lines, show=True):
    if show:
        for line in ("configure terminal", *lines, "end"):
            say(node, line)
    lab.config(node, *lines)


def run(node, cmd, timeout=60):
    say(node, cmd)
    return lab.sh(node, cmd, timeout=timeout)[1]


def fill(task, values):
    """Write values into answers/<task>.yml after their keys, keeping every comment."""
    path = ANSWERS / f"{task}.yml"
    lines = path.read_text().splitlines()
    for i, line in enumerate(lines):
        key = line.split(":")[0].strip()
        if key in values and not line.lstrip().startswith("#"):
            note = line.partition(" #")[2]
            lines[i] = f"{key}: {values[key]}" + (f"   #{note}" if note else "")
    path.write_text("\n".join(lines) + "\n")
    print(f"  {'answers':<10} filled in answers/{task}.yml")


def remember(task, **what):
    lab.STATE.mkdir(parents=True, exist_ok=True)
    (lab.STATE / f"{task}.json").write_text(json.dumps(what))


def wait_client(c, seconds=60):
    code, _ = lab.sh(c, f"capeos-client wait {seconds}", timeout=seconds + 10)
    return code == 0


def wait_ap(name, seconds=90):
    end = time.time() + seconds
    while time.time() < end:
        if lab.aps().get(name, {}).get("state") == "Registered":
            return True
        time.sleep(2)
    return False


STAFF = ["wireless profile policy staff-central", ' description "staff, central switching, VLAN 30"', " vlan 30",
         " no shutdown", " exit",
         "wlan staff 1 STAFF", f" security wpa psk set-key ascii 0 {lab.PASSPHRASE}", " no security wpa akm dot1x",
         " security wpa akm psk", " no shutdown", " exit",
         "wireless tag policy office", " wlan staff policy staff-central"]
BIND_AP2 = ["ap 0e01.0000.0002", " policy-tag office", " site-tag office-site"]


# ── chapter 1 ──────────────────────────────────────────────────────────────────
def solve_1_1():
    joined = sum(1 for r in lab.aps().values() if r["state"] == "Registered")
    tag = lab.ap_tags().get("ap2", ("", "default-policy-tag"))[1]
    fill("1.1", {"aps_joined": joined, "guest_wlan_id": 2, "guest_policy_profile": "guest-local", "guest_vlan": 40,
                 "guest_switching": "local", "ap2_policy_tag": tag, "controller_ip": "10.10.10.2"})


def solve_1_2():
    configure("wlc1", *STAFF)
    wait_client("c1")
    s = lab.client("c1")
    fill("1.2", {"c1_address": (s.get("address") or "").split("/")[0], "c1_band": s.get("band", "")})


def solve_1_3():
    configure("wlc1", "wireless profile policy staff-central", " no shutdown")
    wait_client("c1")
    fill("1.3", {"broken_object": "staff-central"})


def break_1_3():
    configure("wlc1", "wireless profile policy staff-central", " shutdown", show=False)
    print("  Something on wlc1 changed, and c1 can't stay on STAFF any more.\n"
          "  Start with c1's status, then wlc1's log.")


# ── chapter 2 ──────────────────────────────────────────────────────────────────
def solve_2_1():
    configure("wlc1", *BIND_AP2)
    time.sleep(3)
    wait_ap("ap2")
    wait_client("c3")
    fill("2.1", {"ap2_ip": lab.aps().get("ap2", {}).get("ip", ""), "ap2_found_controller_by": "dhcp",
                 "ap2_left_because": "site tag changed"})


def solve_2_2():
    say("you", "make capture AT=ap1:eth1 NAME=2.2 X=reset-ap1")
    subprocess.run([sys.executable, str(lab.ROOT / "lab" / "capture.py"), "--at", "ap1:eth1", "--name", "2.2",
                    "--x", "reset-ap1"])
    fill("2.2", {"capwap_control_port": 5246, "first_message": "Discovery Request", "dtls_version": "1.2",
                 "first_encrypted_message": "Join Request", "ap1_location": "open plan, east"})


def solve_2_3():
    configure("sw1", "interface GigabitEthernet3", " switchport trunk native vlan 20",
              " switchport trunk allowed vlan 20,40")
    say("you", "(ap2 keeps looking for its controller, and finds it again within a few seconds)")
    wait_ap("ap2", 120)
    wait_client("c3", 60)
    fault = json.loads((lab.STATE / "2.3.json").read_text()).get("fault") if (lab.STATE / "2.3.json").exists() else None
    cause = ("ap2's switch port didn't allow VLAN 20, the access points' VLAN" if fault == "allowed"
             else "ap2's switch port had the wrong native VLAN: 99 instead of 20")
    fill("2.3", {"cause": cause})


# The faults are on ap2's switch port, so ap2 loses the controller the way a real access point would: its
# keepalives stop getting answers, and it goes back to looking for a controller it can't reach.
def break_2_3():
    if not lab.ap_tags().get("ap2", ("",))[0] == "office-site":
        configure("wlc1", *BIND_AP2, show=False)      # task 2.1 first, so c3 has an access point to come back to
        time.sleep(3)
        wait_ap("ap2")
    fault = os.environ.get("LAB_FAULT") or random.choice(["native", "allowed"])   # LAB_FAULT: for .maint
    if fault == "native":
        configure("sw1", "interface GigabitEthernet3", " switchport trunk native vlan 99", show=False)
    else:
        configure("sw1", "interface GigabitEthernet3", " switchport trunk allowed vlan 40", show=False)
    remember("2.3", fault=fault)
    print("  Someone changed something, and ap2 is about to lose the controller (it takes about 40 seconds\n"
          "  for it to give up). c3, on ap2, will go offline too. Start with ap2's log (click ap2 on the\n"
          "  Topology tab), then the controller's log.")
    end = time.time() + 120
    while time.time() < end and lab.aps().get("ap2", {}).get("state") == "Registered":
        time.sleep(3)


# ── chapter 3 ──────────────────────────────────────────────────────────────────
def solve_3_1():
    s1, s2 = lab.client("c1"), lab.client("c2")
    fill("3.1", {"c2_address": (s2.get("address") or "").split("/")[0], "c2_ap": "ap1", "c2_band": s2.get("band", ""),
                 "c2_channel": s2.get("channel", ""), "c2_vlan": 40, "c2_switching": "local", "c1_vlan": 30,
                 "c1_switching": "central"})


def solve_3_2():
    configure("wlc1", "wlan staff 1 STAFF", " shutdown", f" security wpa psk set-key ascii 0 {lab.PASSPHRASE}",
              " no shutdown")
    wait_client("c1")
    wait_client("c3")
    fill("3.2", {"log_reason": "wrong key", "reason_code": 15})


def break_3_2():
    configure("wlc1", "wlan staff 1 STAFF", " shutdown", " security wpa psk set-key ascii 0 blue-heron-dawn",
              " no shutdown", show=False)
    print("  IT just changed STAFF's passphrase on wlc1. Nobody told the staff, and their laptops still have the\n"
          "  old one: orange-kite-river. Watch c1's status, then wlc1's log.")


def solve_3_3():
    say("you", "make capture AT=ap1:eth2 NAME=3.3 X=rejoin-c1")
    subprocess.run([sys.executable, str(lab.ROOT / "lab" / "capture.py"), "--at", "ap1:eth2", "--name", "3.3",
                    "--x", "rejoin-c1"])
    fill("3.3", {"auth_algorithm": "Open System", "anonce_message": 1, "first_mic_message": 2,
                 "group_key_message": 3, "after_handshake": "DHCP"})


def solve_3_4():
    run("c1", f"ping -c 2 -W 2 {lab.WEB} >/dev/null")
    run("c2", f"ping -c 2 -W 2 {lab.WEB} >/dev/null")
    say("you", "make capture AT=sw1:eth2 NAME=3.4 X=ping-c1")
    subprocess.run([sys.executable, str(lab.ROOT / "lab" / "capture.py"), "--at", "sw1:eth2", "--name", "3.4",
                    "--x", "ping-c1"])
    table = lab.mac_ports()
    fill("3.4", {"c1_port": table.get(lab.CLIENT_MAC["c1"], (0, ""))[1],
                 "c2_port": table.get(lab.CLIENT_MAC["c2"], (0, ""))[1], "capwap_data_port": 5247})


# ── chapter 4 ──────────────────────────────────────────────────────────────────
FAULTS = {
    "wlan": ("wlc1", ["wlan guest 2 GUEST", " shutdown"], ["wlan guest 2 GUEST", " no shutdown"]),
    "trunk": ("sw1", ["interface GigabitEthernet2", " switchport trunk allowed vlan 20"],
              ["interface GigabitEthernet2", " switchport trunk allowed vlan 20,40"]),
    "tag": ("wlc1", ["ap 0e01.0000.0001", " no policy-tag"], ["ap 0e01.0000.0001", " policy-tag office"]),
    "dhcp": ("sw1", ["no ip dhcp pool guest"],
             ["ip dhcp pool guest", " network 10.10.40.0 255.255.255.0", " default-router 10.10.40.1",
              " dns-server 10.10.40.1"]),
}


def solve_4_1():
    fault = json.loads((lab.STATE / "4.1.json").read_text()).get("fault") if (lab.STATE / "4.1.json").exists() else None
    if not fault:
        sys.exit("  make break T=4.1 hasn't been run: there's no mystery to solve yet")
    node, _, fix = FAULTS[fault]
    configure(node, *fix)
    if fault == "tag":
        time.sleep(3)
        wait_ap("ap1")
    run("c2", "capeos-client leave; capeos-client join")
    wait_client("c2", 60)
    fill("4.1", {"fault": fault})


def break_4_1():
    fault = os.environ.get("LAB_FAULT") or random.choice(list(FAULTS))   # LAB_FAULT: for .maint
    node, lines, _ = FAULTS[fault]
    configure(node, *lines, show=False)
    remember("4.1", fault=fault)
    lab.sh("c2", "capeos-client leave; capeos-client join")
    print("  Something's wrong, and the guest phone, c2, can't get online. Only c2 is your problem here.\n"
          "  Start with c2's status, then work your way back to the network.")


if __name__ == "__main__":
    action, task = sys.argv[1], sys.argv[2]
    fn = globals().get(f"{action}_{task.replace('.', '_')}")
    if not fn:
        sys.exit(f"no {action} for task {task}" + ("   (tasks 1.3, 2.3, 3.2 and 4.1 have one)" if action == "break" else ""))
    print(f"\n  {action} task {task}:\n")
    fn()
    if action == "solve":
        print(f"\n  done. Now: Check task {task} (or make check T={task})\n")
