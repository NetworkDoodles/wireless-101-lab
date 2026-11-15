"""make status · what's running, and where each wireless client is."""
import argparse
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, pathlib.Path(__file__).resolve().parent.as_posix())
import lab  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--wait", action="store_true")
a = ap.parse_args()
if a.wait:
    subprocess.run([sys.executable, str(lab.ROOT / "lab" / "wait.py")])

up = [n for n in lab.ALL if lab.running(n)]
if not up:
    print("\n  the network isn't running. Start it:  make up   (about two minutes)\n")
    sys.exit(1)
down = [n for n in lab.ALL if n not in up]
print(f"\n  running: {', '.join(up)}" + (f"\n  not running: {', '.join(down)}" if down else ""))
aps = lab.aps()
print("\n  access points, as the controller sees them:")
for name in lab.APS:
    row = aps.get(name)
    print(f"    {name:<4} " + (f"{row['state']:<12} {row['ip']}" if row else "not joined"))
print("\n  wireless clients:")
for c in lab.CLIENTS:
    s = lab.client(c)
    print(f"    {c:<4} {s.get('state', '?'):<12} {s.get('ssid', ''):<7} {s.get('address') or ''}")
print("\n  Start with task 1.1:  https://networkdoodles.com/labs/wireless-101-lab/task-1-1/\n")
