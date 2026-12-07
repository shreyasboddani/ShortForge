"""Fetch just the pinned files needed by the local alignment model."""

import hashlib
import os
from pathlib import Path
import sys

os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
os.environ['HF_HUB_DISABLE_XET'] = '1'
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from huggingface_hub import snapshot_download
from media import HOME

folder = HOME / 'voice-alignment'
snapshot_download(
    'Systran/faster-whisper-base.en', revision='3d3d5dee26484f91867d81cb899cfcf72b96be6c',
    local_dir=folder, allow_patterns=['config.json', 'model.bin', 'tokenizer.json', 'vocabulary.txt'],
)
with (folder / 'model.bin').open('rb') as model:
    if hashlib.file_digest(model, 'sha256').hexdigest() != '2a166925539a16005f14ff328359f9b9adb9dc4fb631bb3b227526862e93e2ef':
        raise SystemExit('Alignment model checksum mismatch')
