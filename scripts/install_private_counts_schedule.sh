#!/bin/sh
# macOS: run update_private_counts.py every Monday at 10:00 (or at next wake if asleep).
# Remove with:  launchctl bootout gui/$(id -u)/com.priyavrat7.private-counts
#               rm ~/Library/LaunchAgents/com.priyavrat7.private-counts.plist
set -eu
LABEL=com.priyavrat7.private-counts
SCRIPT="$(cd "$(dirname "$0")" && pwd)/update_private_counts.py"
GH_DIR="$(dirname "$(command -v gh)")"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
cat > "$PLIST" <<PLIST_END
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/usr/bin/python3</string><string>$SCRIPT</string></array>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>$GH_DIR:/usr/bin:/bin</string></dict>
  <key>StartCalendarInterval</key><dict><key>Weekday</key><integer>1</integer><key>Hour</key><integer>10</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/$LABEL.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/$LABEL.log</string>
</dict></plist>
PLIST_END
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Installed. Test now with: launchctl kickstart gui/$(id -u)/$LABEL ; log: $HOME/Library/Logs/$LABEL.log"
