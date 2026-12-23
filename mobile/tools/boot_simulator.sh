#!/bin/bash
# Start a simulator on a CI Mac and give it time to finish its first-start work.
# bootstatus returns while its services still start. UI tests that begin then fail with
# "Timed out waiting for AX loaded notification". The wait ends early on a quiet Mac, and after about five minutes on a busy one.
set -e
sudo mdutil -a -i off > /dev/null || true
xcrun simctl bootstatus "$1" -b
for try in $(seq 1 20); do
  idle=$(top -l 2 -s 3 -n 0 | awk '/^CPU usage/{idle=int($7)} END{print idle+0}')
  echo "CPU menganggur ${idle}%"
  if [ "$idle" -ge 70 ]; then break; fi
  sleep 8
done
