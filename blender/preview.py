"""Render many shot stills in one Blender session (no restart per shot) for fast look checks.

Usage: blender -b -P blender/preview.py -- jobs.json, where jobs.json is a list of journey.py job payloads.
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
import journey  # noqa: E402
import kit  # noqa: E402

if __name__ == '__main__':
    jobs = json.loads(Path(sys.argv[sys.argv.index('--') + 1]).read_text(encoding='utf-8'))
    for number, job in enumerate(jobs, 1):
        print(f'PREVIEW {number}/{len(jobs)}', flush=True)
        kit._cache.clear()  # materials die with each factory reset
        if job.get('strict'):
            import strict
            strict.main(job)
        else:
            journey.main(job)
