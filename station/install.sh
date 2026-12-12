#!/bin/bash
set -eu
cd "$(dirname "$0")"
dir=$(pwd)
user=$(id -un)
[ "$user" != root ] || { echo "Run as your normal Pi user"; exit 1; }
sudo apt-get update
sudo apt-get install -y alsa-utils python3-venv python3-serial python3-numpy python3-opencv
python3 -m venv --system-site-packages .envpi
check='
import cv2, serial
import numpy as np
from pathlib import Path
from phone import Detector
frame = np.zeros((480,640,3), dtype=np.uint8)
detector = Detector(Path.cwd())
detector.detect(frame, None, None)
list(detector.palms(frame))
cv2.FaceDetectorYN.create("yunet.onnx", "", (320,240)).detect(frame[:240,:320])
'
.envpi/bin/python -c "$check" || .envpi/bin/pip install --only-binary=:all: 'opencv-python-headless>=4.8,<5'
.envpi/bin/python -c "$check"
sudo tee /etc/systemd/system/desk-buddy.service >/dev/null <<EOF
[Unit]
Description=Desk Buddy posture clock
After=local-fs.target
[Service]
User=$user
SupplementaryGroups=video dialout audio
WorkingDirectory=$dir
EnvironmentFile=-/etc/default/desk-buddy
ExecStart="$dir/.envpi/bin/python" "$dir/station.py" \$OPTIONS
Restart=always
RestartSec=4
[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable desk-buddy
sudo systemctl restart desk-buddy
sleep 3
sudo systemctl is-active desk-buddy
