"""make check T=1.1 · CH=1 · (nothing)  ·  verifies a task, a chapter or the whole lab.

Every check reads the real network: your answers are compared with what the controller, the switch, the access
points and the clients say right now, and the things you change are tested on the live network.

    python checks/check.py 1.1          one task
    python checks/check.py ch1          one chapter
    python checks/check.py all          everything
"""
import ipaddress
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, (ROOT / "lab").as_posix())
import lab  # noqa: E402

GUIDE = "https://networkdoodles.com/labs/wireless-101-lab"
TTY = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
C = {k: (v if TTY else "") for k, v in dict(g="\033[32m", r="\033[31m", y="\033[33m", c="\033[36m", d="\033[2m",
                                              b="\033[1m", x="\033[0m").items()}


# ── reading your answers ───────────────────────────────────────────────────────
def answers(task):
    """answers/<task>.yml as a dict of strings, read line by line (YAML would turn some answers into numbers)."""
    p = ROOT / "answers" / f"{task}.yml"
    doc = {}
    for line in (p.read_text().splitlines() if p.exists() else []):
        line = line.split(" #")[0].strip()
        if line and not line.startswith("#") and ":" in line:
            key, _, value = line.partition(":")
            doc[key.strip()] = value.strip().strip("'\"")
    return doc


def blank(v):
    return v is None or str(v).strip() == ""


def norm_ip(v):
    s = str(v).strip().split("/")[0]
    try:
        return str(ipaddress.IPv4Address(s))
    except ValueError:
        return None


def norm_port(v):
    """Gi1, gi1, GigabitEthernet1 and 1 are all the same switch port."""
    m = re.fullmatch(r"(?:gi(?:gabitethernet)?)?\s*(\d+)", str(v).strip().lower())
    return f"Gi{m.group(1)}" if m else None


def norm_int(v):
    s = str(v).strip()
    return int(s) if s.isdigit() else None


def norm_band(v):
    s = str(v).strip().lower().replace("ghz", "").strip()
    return s if s in ("2.4", "5", "6") else None


def norm_word(v):
    s = re.sub(r"\s+", " ", str(v).strip().lower().replace("-", " ").replace("_", " "))
    return s or None


NORM = {"ip": norm_ip, "port": norm_port, "int": norm_int, "band": norm_band, "word": norm_word}
WHAT = {"ip": "IPv4 address", "port": "switch port, like Gi1", "int": "whole number", "band": "band: 2.4, 5 or 6",
        "word": "word"}


def ask(doc, key, kind, want, label, hint="but that's not what the network says. Look again."):
    """One answer against the live value(s), with a message that says what's wrong without giving it away."""
    given = doc.get(key)
    if blank(given):
        return False, f"{label}: {key} is still blank in the answers file"
    value = NORM[kind](given)
    if value is None:
        return False, f"{label}: {given!r} isn't a {WHAT[kind]}"
    wants = want if isinstance(want, (set, list, tuple)) else {want}
    wants = {NORM[kind](w) if kind == "word" else w for w in wants}
    if value in wants:
        return True, f"{label}: {given}"
    return False, f"{label}: you wrote {given}, {hint}"


def lease(status, pool):
    """A client's address, or any address its DHCP pool hands out: later tasks make clients rejoin, and a
    rejoin can bring a new lease, so an address answered earlier stays right."""
    now = (status.get("address") or "").split("/")[0]
    return {now, *(f"{pool}.{n}" for n in range(10, 255))} - {""}


def has(doc, key, words, label, hint):
    """An answer in your own words: right if it mentions any of the given key words."""
    given = doc.get(key)
    if blank(given):
        return False, f"{label}: {key} is still blank in the answers file"
    text = norm_word(given)
    if any(w in text for w in words):
        return True, f"{label}: {given}"
    return False, f"{label}: you wrote {given!r}, {hint}"


def need(*nodes):
    down = [n for n in nodes if not lab.ready(n)]
    if down:
        raise RuntimeError(f"{', '.join(down)} isn't running: is the lab up? (make status, make up)")


def state(task):
    """What make break did for a task (lab/.state/<task>.json), or {} if it wasn't run."""
    p = lab.STATE / f"{task}.json"
    return json.loads(p.read_text()) if p.exists() else {}


def connected(c, ssid=None):
    s = lab.client(c)
    ok = s.get("state") == "connected" and (ssid is None or s.get("ssid") == ssid)
    return ok, s


def wlc_section(cfg, start):
    """A block of the controller's running-config: the line starting with `start` and its indented lines."""
    m = re.search(rf"^{re.escape(start)}\n((?: .*\n)*)", cfg + "\n", re.M)
    return m.group(1) if m else None


def capture(name):
    p = lab.CAPTURES / f"{name}.pcapng"
    return p if p.exists() else None


# ── chapter 1 · the controller ────────────────────────────────────────────────
def t1_1():
    need("wlc1")
    doc = answers("1.1")
    aps = lab.aps()
    joined = sum(1 for r in aps.values() if r["state"] == "Registered")
    yield ask(doc, "aps_joined", "int", joined, "access points joined (follow along)")
    yield ask(doc, "guest_wlan_id", "int", 2, "GUEST's WLAN ID (follow along)")
    yield ask(doc, "guest_policy_profile", "word", "guest-local", "GUEST's policy profile (follow along)",
              "but that's not the profile the office policy tag maps GUEST to. Look at the policy tag.")
    yield ask(doc, "guest_vlan", "int", 40, "the guests' VLAN (follow along)")
    yield ask(doc, "guest_switching", "word", "local", "where guest traffic leaves the network (follow along)",
              "but look at the profile again: does it say central switching, or no central switching?")
    tags = lab.ap_tags()
    yield ask(doc, "ap2_policy_tag", "word", {"default-policy-tag", tags.get("ap2", ("", ""))[1]},
              "ap2's policy tag (challenge)")
    yield ask(doc, "controller_ip", "ip", "10.10.10.2", "the controller's address (challenge)",
              "but that's not the address on the wireless management interface.")


def t1_2():
    need("wlc1", "c1")
    doc = answers("1.2")
    cfg = lab.show("wlc1", "show running-config")
    wlan = wlc_section(cfg, "wlan staff 1 STAFF")
    yield wlan is not None, "a WLAN named staff, ID 1, SSID STAFF"
    yield (wlan is not None and "security wpa psk set-key" in wlan and " security wpa akm psk" in wlan
           and "no security wpa akm dot1x" in wlan), "it's WPA2 personal: a passphrase, PSK on, 802.1X off"
    yield wlan is not None and " no shutdown" in wlan, "it's turned on (no shutdown)"
    pol = wlc_section(cfg, "wireless profile policy staff-central")
    yield (pol is not None and " vlan 30" in pol and "no central switching" not in pol and " no shutdown" in pol,
           "a policy profile named staff-central: VLAN 30, central switching, turned on")
    tag = wlc_section(cfg, "wireless tag policy office") or ""
    yield " wlan staff policy staff-central" in tag, "the office policy tag gives STAFF the staff-central profile"
    ok, s = connected("c1", "STAFF")
    yield ok, f"c1 joined STAFF: it's {s.get('state', 'not answering')}"
    yield lab.pings("c1", lab.WEB), "c1 reaches web, 10.10.50.10"
    yield ask(doc, "c1_address", "ip", lease(s, "10.10.30"), "c1's address (follow along)")
    yield ask(doc, "c1_band", "band", s.get("band"), "c1's band (follow along)")


def t1_3():
    need("wlc1", "c1", "c3")
    doc = answers("1.3")
    yield ask(doc, "broken_object", "word", {"staff-central", "staff central"}, "what was turned off (challenge)",
              "but that one is on. Which profile does STAFF use, and is it ENABLED?")
    out = lab.show("wlc1", "show wireless profile policy summary")
    on = bool(re.search(r"^staff-central\s.*\bENABLED\b", out, re.M))
    yield on, "staff-central is turned on again"
    ok, s = connected("c1", "STAFF")
    yield ok, f"c1 is back on STAFF: it's {s.get('state', 'not answering')}"


# ── chapter 2 · access points join ────────────────────────────────────────────
def t2_1():
    need("wlc1", "ap2", "c3")
    doc = answers("2.1")
    aps = lab.aps()
    yield ask(doc, "ap2_ip", "ip", lease({"address": aps.get("ap2", {}).get("ip")}, "10.10.20"),
              "ap2's address (follow along)")
    yield ask(doc, "ap2_found_controller_by", "word", {"dhcp", "dhcp option 138", "option 138"},
              "how ap2 found the controller (follow along)",
              "but ap2's own log says which discovery method gave it the controller first. What did the switch's DHCP pool hand it?")
    yield has(doc, "ap2_left_because", ["site tag"], "why ap2 left and rejoined (follow along)",
              "but the controller's log gives a different reason. Look for AP_LEFT.")
    tags = lab.ap_tags().get("ap2", ())
    yield (len(tags) >= 2 and tags[0] == "office-site" and tags[1] == "office",
           f"ap2 has the office tags: site {tags[0] if tags else '?'}, policy {tags[1] if len(tags) > 1 else '?'}")
    ok, s = connected("c3", "STAFF")
    yield ok, f"c3, on ap2, joined STAFF: it's {s.get('state', 'not answering')}"


def t2_2():
    doc = answers("2.2")
    pcap = capture("2.2")
    keys = lab.CAPTURES / "2.2.keys"
    yield pcap is not None, "captures/2.2.pcapng exists (make capture AT=ap1:eth1 NAME=2.2 X=reset-ap1)"
    yield keys.exists(), "captures/2.2.keys exists (the capture copies it from the controller)"
    if pcap and keys.exists():
        rows = lab.fields(pcap, "capwap.control.header.message_type == 3", "frame.number",
                          extra=["-o", f"tls.keylog_file:{keys}"])
        yield bool(rows), "with the key log, the capture decrypts to a CAPWAP Join Request"
    yield ask(doc, "capwap_control_port", "int", 5246, "the CAPWAP control port (follow along)")
    yield ask(doc, "first_message", "word", {"discovery request", "discovery"}, "ap1's first CAPWAP message (follow along)",
              "but that comes later. What does an AP have to do before it can join anything?")
    yield ask(doc, "dtls_version", "word", {"1.2", "dtls 1.2", "dtlsv1.2"}, "the DTLS version (follow along)",
              "but look at the Server Hello: which version did the two sides agree on?")
    yield ask(doc, "first_encrypted_message", "word", {"join request", "join"}, "the first decrypted message (follow along)")
    yield ask(doc, "ap1_location", "word", "open plan, east", "ap1's location (challenge)")


def t2_3():
    need("wlc1", "sw1", "ap2", "c3")
    doc = answers("2.3")
    fault = state("2.3").get("fault")
    words = {"native": ["native", "vlan 99", "untagged"], "allowed": ["allowed", "vlan 20", "not allowed"]}
    if fault:
        yield has(doc, "cause", words[fault], "what stopped ap2 (challenge)",
                  "but that isn't it. Compare ap2's switch port with ap1's, the one that works.")
    else:
        yield False, "make break T=2.3 hasn't been run (it sets up the problem)"
    cfg = lab.show("sw1", "show running-config")
    port = re.search(r"^interface GigabitEthernet3\n((?: .*\n)*)", cfg + "\n", re.M)
    body = port.group(1) if port else ""
    yield " switchport trunk native vlan 20" in body, "ap2's port has VLAN 20 untagged (native), like ap1's"
    allowed = re.search(r" switchport trunk allowed vlan (\S+)", body)
    vlans = set()
    for part in (allowed.group(1).split(",") if allowed else ["1-4094"]):
        a, _, b = part.partition("-")
        vlans |= set(range(int(a), int(b or a) + 1))
    yield {20, 40} <= vlans, "ap2's port allows VLANs 20 and 40, like ap1's"
    yield lab.aps().get("ap2", {}).get("state") == "Registered", "ap2 has joined the controller again"
    ok, s = connected("c3", "STAFF")
    yield ok, f"c3 is back on STAFF: it's {s.get('state', 'not answering')}"


# ── chapter 3 · clients ───────────────────────────────────────────────────────
def t3_1():
    need("wlc1", "c1", "c2")
    doc = answers("3.1")
    s2 = lab.client("c2")
    yield ask(doc, "c2_address", "ip", lease(s2, "10.10.40"), "c2's address (follow along)")
    yield ask(doc, "c2_ap", "word", lab.wireless_clients().get(lab.CLIENT_MAC["c2"], {}).get("ap", "ap1"),
              "c2's access point (follow along)")
    yield ask(doc, "c2_band", "band", s2.get("band"), "c2's band (follow along)")
    yield ask(doc, "c2_channel", "int", s2.get("channel"), "c2's channel (follow along)")
    yield ask(doc, "c2_vlan", "int", 40, "c2's VLAN (follow along)")
    yield ask(doc, "c2_switching", "word", "local", "c2's switching (follow along)")
    yield ask(doc, "c1_vlan", "int", 30, "c1's VLAN (challenge)")
    yield ask(doc, "c1_switching", "word", "central", "c1's switching (challenge)")


def t3_2():
    need("wlc1", "c1", "c3")
    doc = answers("3.2")
    yield ask(doc, "log_reason", "word", "wrong key", "the reason in wlc1's log (challenge)",
              "but look for the CLIENT_LEFT lines after the change.")
    yield ask(doc, "reason_code", "int", 15, "the reason code (challenge)",
              "but capeos-client status gives the code in its Last failure line.")
    for c in ("c1", "c3"):
        ok, s = connected(c, "STAFF")
        yield ok, f"{c} is back on STAFF: it's {s.get('state', 'not answering')}"


def t3_3():
    doc = answers("3.3")
    pcap = capture("3.3")
    yield pcap is not None, "captures/3.3.pcapng exists (make capture AT=ap1:eth2 NAME=3.3 X=rejoin-c1)"
    if pcap:
        assoc = lab.fields(pcap, "wlan.fc.type_subtype == 0x0001", "frame.number")
        eapol = lab.fields(pcap, "eapol.type == 3", "frame.number")
        yield bool(assoc), "it holds c1's Association Response"
        yield len(eapol) >= 4, f"and the four-way handshake ({len(eapol)} EAPOL-Key frames)"
    yield ask(doc, "auth_algorithm", "word", {"open system", "open"}, "the authentication algorithm (follow along)")
    yield ask(doc, "anonce_message", "int", 1, "the message with the ANonce (follow along)")
    yield ask(doc, "first_mic_message", "int", 2, "the first message with a MIC (follow along)",
              "but look at the Key Information flags: which is the first message with Key MIC set?")
    yield ask(doc, "group_key_message", "int", 3, "the message with the group key (challenge)")
    yield ask(doc, "after_handshake", "word", {"dhcp", "bootp"}, "what c1 does right after the handshake (challenge)",
              "but c1 has no address yet. What does a new host do first?")


def t3_4():
    need("sw1", "c1", "c2")
    doc = answers("3.4")
    table = lab.mac_ports()
    yield ask(doc, "c1_port", "port", table.get(lab.CLIENT_MAC["c1"], (0, "Gi1"))[1], "where sw1 learns c1 (follow along)",
              "but that's not where sw1's MAC address table says. Ping web from c1 first.")
    yield ask(doc, "c2_port", "port", table.get(lab.CLIENT_MAC["c2"], (0, "Gi2"))[1], "where sw1 learns c2 (follow along)")
    pcap = capture("3.4")
    yield pcap is not None, "captures/3.4.pcapng exists (make capture AT=sw1:eth2 NAME=3.4 X=ping-c1)"
    if pcap:
        rows = lab.fields(pcap, "udp.port == 5247 && icmp", "frame.number")
        yield bool(rows), "it holds c1's pings, inside CAPWAP data"
    yield ask(doc, "capwap_data_port", "int", 5247, "the CAPWAP data port (challenge)")


# ── chapter 4 · troubleshooting ───────────────────────────────────────────────
def t4_1():
    need("wlc1", "sw1", "ap1", "c2")
    doc = answers("4.1")
    fault = state("4.1").get("fault")
    if fault:
        yield ask(doc, "fault", "word", fault, "which fault it was (challenge)",
                  "but that part is fine. What do wlc1's views and log, and sw1, say?")
    else:
        yield False, "make break T=4.1 hasn't been run (it sets up the mystery)"
    ok, s = connected("c2", "GUEST")
    yield ok, f"c2 is on GUEST: it's {s.get('state', 'not answering')}"
    yield bool(s.get("address")), f"c2 has an address: {s.get('address') or 'none'}"
    yield lab.pings("c2", lab.WEB), "c2 reaches web, 10.10.50.10"


# ── the tasks ──────────────────────────────────────────────────────────────────
TASKS = {
    "1.1": "read the controller",
    "1.2": "build the staff WLAN",
    "1.3": "the laptops that dropped",
    "2.1": "bind ap2",
    "2.2": "capture an access point joining",
    "2.3": "the access point that won't join",
    "3.1": "read a client",
    "3.2": "the new passphrase",
    "3.3": "capture a client joining",
    "3.4": "central and local switching",
    "4.1": "the mystery",
}
CHAPTERS = {1: "the controller", 2: "access points join", 3: "clients", 4: "troubleshooting"}


def report(t):
    print(f"{C['c']}╭─{C['x']} {C['b']}task {t}{C['x']} {C['d']}·{C['x']} {TASKS[t]}", flush=True)
    results = []
    try:
        for ok, msg in globals()[f"t{t.replace('.', '_')}"]():
            ok = bool(ok)
            results.append(ok)
            print(f"{C['c']}│{C['x']}  {C['g'] + '✓' if ok else C['r'] + '✗'}{C['x']} {msg}", flush=True)
    except Exception as e:  # a half-finished task shouldn't crash the checker
        results.append(False)
        print(f"{C['c']}│{C['x']}  {C['r']}✗{C['x']} {str(e).splitlines()[0][:160] if str(e) else type(e).__name__}")
    passed = sum(results)
    done = passed == len(results)
    tail = (f"{C['g']}verified{C['x']}" if done else
            f"{C['y']}stuck?{C['x']} the hints and the answer are on the guide page  "
            f"{C['d']}{GUIDE}/task-{t.replace('.', '-')}/{C['x']}")
    print(f"{C['c']}╰─{C['x']} {passed}/{len(results)} checks passed  {tail}\n")
    return done


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    if arg.startswith("ch"):
        n = int(arg[2:])
        print(f"{C['b']}chapter {n} · {CHAPTERS.get(n, '')}{C['x']}\n")
        sys.exit(0 if all([report(t) for t in TASKS if t.startswith(f"{n}.")]) else 1)
    if arg == "all":
        done = [t for t in TASKS if report(t)]
        print(f"{C['b']}{len(done)}/{len(TASKS)} tasks verified{C['x']}")
        sys.exit(0 if len(done) == len(TASKS) else 1)
    if arg not in TASKS:
        sys.exit(f"no task {arg}: tasks are {', '.join(TASKS)}")
    sys.exit(0 if report(arg) else 1)
