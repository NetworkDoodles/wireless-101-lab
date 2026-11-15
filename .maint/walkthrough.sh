#!/usr/bin/env bash
# Maintainers: every task, start to finish, with make solve (and make break where a task has one), then make
# check. Run it as vscode in a fresh dev container, from a fresh clone of main, with the lab up:
#   bash .maint/walkthrough.sh 2>&1 | tee /tmp/walkthrough.log
# Each task's check must fail before it's solved (blank answers) and pass after.
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
for t in 1.1 1.2 1.3 2.1 2.2 2.3 3.1 3.2 3.3 3.4 4.1; do
  printf '\n\033[1m── task %s\033[0m\n' "$t"
  case "$t" in 1.3|2.3|3.2|4.1) make -s break T="$t";; esac
  if make -s check T="$t" >/dev/null 2>&1; then echo "  ✗ the check passed before the task was done"; fail=1; fi
  make -s solve T="$t" >/dev/null 2>&1
  if make -s check T="$t" | grep '╰─'; then :; fi
  make -s check T="$t" >/dev/null 2>&1 || { echo "  ✗ task $t didn't verify"; make -s check T="$t"; fail=1; }
done
# Every fault of the random challenges, not just the one the first pass picked.
for f in native allowed; do
  printf '\n\033[1m── task 2.3, fault %s\033[0m\n' "$f"
  LAB_FAULT=$f make -s break T=2.3 >/dev/null; make -s solve T=2.3 >/dev/null 2>&1
  make -s check T=2.3 | grep '╰─' || fail=1
done
for f in wlan trunk tag dhcp; do
  printf '\n\033[1m── task 4.1, fault %s\033[0m\n' "$f"
  LAB_FAULT=$f make -s break T=4.1 >/dev/null
  sleep 15
  if make -s check T=4.1 >/dev/null 2>&1; then echo "  ✗ c2 still works with fault $f"; fail=1; fi
  make -s solve T=4.1 >/dev/null 2>&1
  make -s check T=4.1 | grep '╰─' || fail=1
done
printf '\n\033[1m── everything\033[0m\n'
make -s check | tail -1
exit $fail
