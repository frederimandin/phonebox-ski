#!/usr/bin/env bash
# Installs (or updates) the user's launchd job that runs the ski collector every hour.
#   ./install.sh            install and start
#   ./install.sh --remove   stop and remove
set -euo pipefail

label="net.local.phonebox-ski"
here="$(cd "$(dirname "$0")" && pwd)"
target="$HOME/Library/LaunchAgents/$label.plist"
domain="gui/$(id -u)"

if [ "${1:-}" = "--remove" ]; then
  launchctl bootout "$domain/$label" 2>/dev/null || true
  rm -f "$target"
  echo "Job $label removed."
  exit 0
fi

python="$(command -v python3)" || { echo "python3 not found" >&2; exit 1; }
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
sed -e "s#__PYTHON__#$python#" -e "s#__SCRIPT__#$here/ski_collector.py#" -e "s#__HOME__#$HOME#g" \
  "$here/launchd/$label.plist" > "$target"
launchctl bootout "$domain/$label" 2>/dev/null || true
launchctl bootstrap "$domain" "$target"
echo "Job $label installed: $target (log: ~/Library/Logs/phonebox-ski.log)"
