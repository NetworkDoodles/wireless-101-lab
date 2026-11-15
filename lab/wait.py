"""Wait until the controller and the switch have booted, both access points have joined the controller, and the
guest phone (c2) is online: the starting point of task 1.1."""
import sys
import time
import pathlib

sys.path.insert(0, pathlib.Path(__file__).resolve().parent.as_posix())
import lab  # noqa: E402

deadline = time.time() + 300
while True:
    pending = [n for n in lab.ALL if not lab.ready(n)]
    if not pending:
        joined = {name for name, row in lab.aps().items() if row["state"] == "Registered"}
        pending += [f"{ap} to join the controller" for ap in lab.APS if ap not in joined]
    if not pending and lab.client("c2").get("state") != "connected":
        pending = ["the guest phone, c2, to join GUEST"]
    if not pending:
        break
    if time.time() > deadline:
        sys.exit(f"these didn't come up in 5 minutes: {', '.join(pending)}   (docker logs <name> says why)")
    print(f"  waiting for {', '.join(pending)} ...", flush=True)
    time.sleep(5)
print("\n  the network is up: a controller, a switch, two access points, three wireless clients and a web server."
      "\n  Start with task 1.1.\n")
