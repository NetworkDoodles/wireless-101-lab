# Wireless 101, part 2: hands on

**[▶ Open the lab](https://labs.networkdoodles.com/open/wireless-101-lab)**: one click, nothing to install

The hands-on lab for [Wireless 101](https://networkdoodles.com/lessons/wireless-101/). You run a small office's
wireless network: a wireless controller, two access points, three wireless clients and a switch. You build a
WLAN, bind access points to it, watch laptops and phones join, capture an access point joining its controller and
a laptop joining a WLAN (probe, authentication, association, the four-way handshake), and fix what breaks.

**The guide:** https://networkdoodles.com/labs/wireless-101-lab/

```
                 ┌── wlc1   wireless controller, 10.10.10.2
                 │
  sw1 (switch) ──┼── ap1 ~~ c1  staff laptop  (STAFF, WPA2)
  VLANs, routing │        ~~ c2  guest phone   (GUEST, open)
  and DHCP       ├── ap2 ~~ c3  staff laptop  (STAFF, WPA2)
                 └── web    10.10.50.10
```

Nothing here is radio. Each client's `wlan0` is a cable to a spare port of its access point that carries real
802.11 frames inside Ethernet, so a capture on it shows a real join.

## Start

**Open the lab** (the link above, or the button on the [guide's page](https://networkdoodles.com/labs/wireless-101-lab/))
and sign in with GitHub. It creates your own codespace, on your GitHub account's free allowance, and opens the lab
app: the guide on the left, the Topology, VS Code and Wireshark in tabs. The first start takes a few minutes; the
top bar says **network up** when it's ready. Then follow
[task 1.1](https://networkdoodles.com/labs/wireless-101-lab/task-1-1/): **Check task**, under the guide, checks
your work.

On your own laptop instead: open the repo in its dev container (VS Code's *Reopen in Container*, or
`npx @devcontainers/cli up --workspace-folder .`), then the lab app is at http://localhost:8000.

## Commands

| Command | What it does |
|---|---|
| `make shell H=wlc1` | the controller's CLI (also `sw1`; a client's shell for `c1` to `c3`; an access point's log for `ap1`, `ap2`) |
| `make status` | what's running, the access points and the clients |
| `make capture AT=ap1:eth2 NAME=3.3 X=rejoin-c1` | capture on a port while the lab does something (`X=reset-ap1`, `rejoin-c1`, `ping-c1`, ...) |
| `make ports` | every port you can capture on |
| `make wireshark` | Wireshark in your browser, with `captures/` in File › Open |
| `tshark -r captures/3.3.pcapng` | a capture in the terminal |
| `make check T=1.1` | check a task (`CH=1` checks a chapter, nothing checks them all) |
| `make solve T=1.1` | stuck? does the task for you and fills in its answers, printing every step |
| `make break T=1.3` | set up a challenge's problem (tasks 1.3, 2.3, 3.2 and 4.1) |
| `make help` | everything else |

## What's inside

- **wlc1** runs CapeOS Beacon, a lab wireless controller with an IOS-XE-style CLI. **ap1** and **ap2** run the
  CapeOS lab access point, and **c1** to **c3** the CapeOS lab wireless client: all three from
  [CapeOS](https://gitlab.com/networkdoodles/capeos), Beacon 0.0.2. **sw1** runs CapeOS Bolt 0.11.1. **web** is a
  small Alpine Linux server.
- The access points join the controller over CAPWAP, protected by DTLS. The controller writes the DTLS keys to a
  key log (a lab setting), and `make capture ... X=reset-ap1` copies it next to the capture so Wireshark can
  decrypt the join.
- `lab/shark/plugins/capeos-air.lua` is a small Wireshark dissector: it reads the air link's frames as 802.11,
  and decrypted CAPWAP as CAPWAP. tshark and the browser Wireshark both load it.

Nothing in this lab protects anything: the passphrase is a published example, the lab CA's key is public, and the
"air" is a wire anyone on the lab can read.
