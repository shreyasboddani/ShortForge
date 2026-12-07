"""Reproduce local reference probe, transcriptions and contact sheets."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from media import HOME, Limits, command, tool


def process(item):
    index, source = item
    output = HOME / 'references' / str(index)
    output.mkdir(parents=True, exist_ok=True)
    ff, probe = tool('ffmpeg'), tool('ffprobe')
    limits = Limits(900)
    data = command([probe, '-v', 'error', '-show_format', '-show_streams', '-of', 'json', source], limits)
    (output / 'probe.json').write_text(data, encoding='utf-8')
    for old in output.glob('[0-9][0-9][0-9].jpg'):
        old.unlink()
    for old in output.glob('contact-*.jpg'):
        old.unlink()
    command([ff, '-v', 'error', '-y', '-i', source, '-vf',
             'fps=1/2:start_time=0,scale=150:266:force_original_aspect_ratio=decrease,pad=150:266:(ow-iw)/2:(oh-ih)/2',
             output / '%03d.jpg'], limits)
    command([ff, '-v', 'error', '-y', '-i', source, '-vn', '-ac', '1', '-ar', '16000',
             output / 'audio.wav'], limits)
    cuts = command([ff, '-hide_banner', '-i', source, '-an', '-vf',
                    "scale=180:-1,select='gt(scene,0.26)',showinfo", '-f', 'null', '-'], limits)
    (output / 'cuts.txt').write_text('\n'.join(re.findall(r'pts_time:([\d.]+)', cuts)) + '\n', encoding='ascii')
    levels = command([ff, '-hide_banner', '-i', source, '-vn', '-af', 'volumedetect',
                      '-f', 'null', '-'], limits)
    (output / 'levels.txt').write_text('\n'.join(re.findall(r'(?:mean_volume|max_volume):.*', levels)),
                                       encoding='utf-8')
    frames = sorted(output.glob('[0-9][0-9][0-9].jpg'))
    for page, start in enumerate(range(0, len(frames), 24), 1):
        batch = frames[start:start + 24]
        sheet = Image.new('RGB', (150 * 8, 288 * ((len(batch) + 7) // 8)), '#14181e')
        draw = ImageDraw.Draw(sheet)
        for i, frame in enumerate(batch):
            x, y = i % 8 * 150, i // 8 * 288
            with Image.open(frame) as image:
                sheet.paste(image, (x, y))
            draw.text((x + 6, y + 269), f'{2 * (start + i):02d}s', fill='white')
        sheet.save(output / f'contact-{page}.jpg', quality=92)

    whisper = HOME / 'tools/whisper-1.8.3'
    cli = next(whisper.rglob('whisper-cli.exe'), None)
    if cli is None:
        print(f'{index}: audio extracted; run setup.ps1 -ReferenceTools for local transcription.')
    else:
        command([cli, '-m', whisper / 'ggml-base.en.bin', '-ng', '-t', '3', '-f', output / 'audio.wav',
                 '-oj', '-of', output / 'transcript', '-np'], limits)
    print(f'{index}: {json.loads(data)["format"]["duration"]} s, {len(frames)} frames, {output}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('videos', nargs='+', type=Path)
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=2) as executor:
        list(executor.map(process, enumerate((path.resolve(strict=True) for path in args.videos), 1)))
