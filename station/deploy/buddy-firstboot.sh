#!/bin/bash
set -euo pipefail
boot=/boot/firmware
cd "$boot"
exec >>buddy-install.log 2>&1
echo "Starting one-time Desk Buddy update"
echo 'f291f3c1682d56ba2ea025c06c768ff521da0286b9a12673d053201e3b81474d  cmdline.before-buddy' | sha256sum -c -
cp cmdline.before-buddy cmdline.buddy-next
sync
mv -f cmdline.buddy-next cmdline.txt
sync

# Once normal boot is restored, return success to request the single reboot,
# including on a failed update. The log records the actual installation result.
finish() {
  local result=$?
  trap - EXIT
  if (( result != 0 )); then
    echo "UPDATE FAILED ($result). Normal boot restored. See errors above."
  fi
  sync
  exit 0
}
trap finish EXIT
expected=6a26fae284cf5be817d0c4c118ec70669105867018bf0538a1f81ba518455106
archive=
for candidate in BUDTRAIN.ZIP FSCK*.???; do
  [[ -f "$candidate" ]] || continue
  actual=$(sha256sum -- "$candidate")
  if [[ "${actual%% *}" == "$expected" ]]; then
    archive="$candidate"
    break
  fi
done
[[ -n "$archive" ]] || { echo "Verified Buddy update package missing"; exit 1; }
echo "Verified update package: $archive"
service=desk-buddy.service
systemctl cat "$service" >/dev/null
command -v arecord >/dev/null
systemctl --no-reload enable "$service"
systemctl stop "$service"
runuser -u buddy -- /bin/bash -s -- "$boot/$archive" <<'INSTALL'
set -euo pipefail
cd /home/buddy/station
test -x .envpi/bin/python
test -d vosk-model-small-en-us-0.15
stage=$(mktemp -d /home/buddy/buddy-update.XXXXXXXX)
echo "Backup folder: $stage/backup"
python3 -m zipfile -e "$1" "$stage/new"
mkdir "$stage/backup"
files=()
while IFS= read -r file; do files+=("$file"); done < <(cd "$stage/new" && find . -type f)
for file in "${files[@]}"; do
  if [[ -f "$file" ]]; then
    mkdir -p "$stage/backup/$(dirname "$file")"
    cp -p "$file" "$stage/backup/$file"
  fi
done
restore() {
  trap - ERR INT TERM
  echo "Rolling back the project files"
  for file in "${files[@]}"; do
    if [[ -f "$stage/backup/$file" ]]; then
      cp -p "$stage/backup/$file" "$file"
    elif [[ -f "$file" ]]; then
      mv "$file" "$stage/new/$file"
    fi
  done
  exit 1
}
trap restore ERR INT TERM
mkdir -p feather tests
for file in "${files[@]}"; do
  cp "$stage/new/$file" "$file"
done
.envpi/bin/python tests/bindings_check.py
.envpi/bin/python tests/cpu_compatibility_check.py
.envpi/bin/python tests/partial_face_check.py
.envpi/bin/python tests/posture_priority_check.py
.envpi/bin/python -c 'import behavior; from pathlib import Path; behavior.self_check(Path.cwd()); import station, serial, voice; decoder=voice.Decoder(); decoder.close()'
trap - ERR INT TERM
echo "Project files installed and offline speech model loaded"
INSTALL
echo "UPDATE INSTALLED. Normal boot will start Desk Buddy."
# Check readiness if the devices are already available during this special boot.
if timeout 15 systemctl start "$service"; then
  invocation=$(systemctl show "$service" -p InvocationID --value)
  for attempt in {1..15}; do
    if journalctl "_SYSTEMD_INVOCATION_ID=$invocation" --no-pager -o cat | grep -F 'Offline voice commands ready'; then
      exit 0
    fi
    sleep 1
  done
fi
echo "Microphone readiness unconfirmed during installation. Check after normal boot."
journalctl -u "$service" -n 15 --no-pager
