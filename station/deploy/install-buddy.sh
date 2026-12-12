#!/bin/bash
# Run as the regular Pi account that owns ~/station.
set -euo pipefail
archive="$(dirname "$0")/BUDTRAIN.ZIP"
cd "$HOME/station"
test -x .envpi/bin/python || { echo "Missing ~/station/.envpi"; exit 1; }
command -v arecord >/dev/null || { echo "Install alsa-utils first"; exit 1; }
service=desk-buddy.service
systemctl cat "$service" >/dev/null
stage=$(mktemp -d "$HOME/buddy-update.XXXXXXXX")
python3 -m zipfile -e "$archive" "$stage/new"
mkdir "$stage/backup"
echo "Backup folder: $stage/backup"
.envpi/bin/python -c 'import cv2,numpy,serial,ctypes; ctypes.CDLL("./libvosk.so")'
test -d vosk-model-small-en-us-0.15
files=(station.py index.html phone.py phone.onnx palm.onnx phone_filter.json test_phone.py install.sh README.md feather/feather.ino feather/oled_display.h feather/buddy_face.h voice.py test_voice.py stars.py test_stars.py fishing.py test_fishing.py feather/fishing.h music.py test_music.py feather/music.h tests/station_check.py behavior.py behavior_model.json behavior_bindings.zip face_landmarker.task libmediapipe.so)
for file in "${files[@]}"; do
  test -f "$stage/new/$file"
  if [[ -f "$file" ]]; then
    mkdir -p "$stage/backup/$(dirname "$file")"
    cp -p "$file" "$stage/backup/$file"
  fi
done
sudo -v
was_active=$(systemctl is-active "$service" || true)
rollback() {
  trap - ERR INT TERM
  echo "Update failed. Restoring previous files."
  sudo systemctl stop "$service"
  for file in "${files[@]}"; do
    if [[ -f "$stage/backup/$file" ]]; then
      cp -p "$stage/backup/$file" "$file"
    elif [[ -f "$file" ]]; then
      mv "$file" "$stage/new/$file"
    fi
  done
  if [[ "$was_active" == active ]]; then sudo systemctl start "$service"; fi
  exit 1
}
sudo systemctl stop "$service"
trap rollback ERR INT TERM
mkdir -p feather tests
for file in "${files[@]}"; do
  cp "$stage/new/$file" "$file"
done
.envpi/bin/python -c 'import behavior; from pathlib import Path; behavior.self_check(Path.cwd()); import station, voice; decoder=voice.Decoder(); decoder.close()'
sudo systemctl enable "$service"
sudo systemctl start "$service"
sleep 4
systemctl is-active --quiet "$service"
trap - ERR INT TERM
echo "Installed. Waiting for the local microphone."
invocation=$(systemctl show "$service" -p InvocationID --value)
for attempt in {1..15}; do
  if sudo journalctl "_SYSTEMD_INVOCATION_ID=$invocation" --no-pager -o cat | grep -F 'Offline voice commands ready'; then
    echo 'Try saying Fishing, Music or Home. The panel can stay closed.'
    exit 0
  fi
  sleep 1
done
echo "Service installed. Microphone readiness is unconfirmed. Recent logs follow."
sudo journalctl -u "$service" -n 15 --no-pager
exit 2
