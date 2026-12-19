#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
mkdir -p models
model=models/face_landmarker.task
if ! shasum -a 256 -c models/checksum.sha256; then
    curl -fSL --retry 3 https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -o "$model.download"
    echo "$(cut -d ' ' -f1 models/checksum.sha256)  $model.download" | shasum -a 256 -c -
    mv "$model.download" "$model"
fi
