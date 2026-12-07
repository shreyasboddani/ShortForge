"""Reproducible local inference and render benchmarks."""

import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.request import Request

from media import HOME, Limits, ROOT, command, elapsed, read_json, save_json, tool
from story import Episode, LOCAL_DIRECT, OLLAMA, local_model_tag, ollama, story_payload
from studio import local_writer, worker_lock


def timed_chat(payload, limits):
    start = time.perf_counter()
    first = None
    fragments = []
    payload = payload | {'stream': True, 'keep_alive': '2m'}
    request = Request(OLLAMA + '/api/chat', json.dumps(payload).encode(), {'Content-Type': 'application/json'})
    with LOCAL_DIRECT.open(request, timeout=min(300, limits.check())) as response:
        for line in response:
            limits.check()
            item = json.loads(line)
            if item.get('error'):
                raise RuntimeError(item['error'])
            content = item.get('message', {}).get('content', '')
            if content:
                first = first if first is not None else elapsed(start)
                fragments.append(content)
            if item.get('done'):
                break
        else:
            raise RuntimeError('Ollama did not finish the response')
    metrics = {key: item.get(key) for key in ('load_duration', 'total_duration', 'eval_count', 'eval_duration',
                                            'prompt_eval_count', 'prompt_eval_duration', 'done_reason')}
    metrics.update(first_token_seconds=first, elapsed_seconds=elapsed(start))
    for count, duration, key in [('eval_count', 'eval_duration', 'generation_tps'),
                                 ('prompt_eval_count', 'prompt_eval_duration', 'prompt_tps')]:
        metrics[key] = round(metrics[count] / metrics[duration] * 1e9, 2) if metrics.get(duration) else None
    return ''.join(fragments), metrics


def bench_models(models, quick, output):
    limits = Limits(1800)
    common = 'Write clearly. Avoid unsafe or private material. Follow the supplied scoring task.'
    facts = {
        'mission-A': 'The fictional Lumen spacecraft carries two cameras. It takes one photo per minute.',
        'experiment-B': 'Lumen returned 120 photos from its first two-hour experiment. No later experiment is reported.',
    }
    tests = [
        ('premises', 'Pitch three distinct original age-appropriate short film conflicts for a miniature set. '
         'Each needs a visible setup and an earned final image. Avoid curses, floating numbers and footprints.'),
        ('edit', 'Rewrite this weak mini-story into short believable dialogue ending with a visual gag: '
         'My boss asks me to file a cloud. I file it. It rains. Then we both laugh. Explain one meaningful change.'),
        ('grounded', 'Write a punchy two-sentence explanation of what this fictional mission did. '
         f'Cite source IDs and leave unknown details unanswered. Sources: {json.dumps(facts)}'),
    ]
    with worker_lock(), local_writer(limits):
        inventory = {item['name']: item for item in ollama('/api/tags').get('models', [])}
        all_results = {}
        for model in models:
            if not local_model_tag(model) or not inventory.get(model, {}).get('size'):
                raise ValueError(f'Local model {model} is unavailable')
            results = []
            try:
                tasks = [
                    ('comedy_30', story_payload(model, 'comedy',
                                               'A customer disputes an invoice for borrowed silence.',
                                               '', 30, []), True),
                    ('emotion_60', story_payload(model, 'block_story',
                                                 'At a roof garden, someone must choose which sound to preserve.',
                                                 '', 60, []), True),
                ]
                for name, prompt in tests:
                    tasks.append((name, {'model': model, 'think': False,
                                         'options': {'num_ctx': 4096, 'num_predict': 500, 'temperature': .7},
                                         'messages': [{'role': 'system', 'content': common},
                                                      {'role': 'user', 'content': prompt}]}, False))
                source = HOME / 'lookdev/insert/frame-0015.jpg'
                if not quick and source.exists():
                    tasks.append(('visual', {'model': model, 'think': False,
                                             'options': {'num_ctx': 4096, 'num_predict': 350},
                                             'messages': [{'role': 'user',
                                                           'content': 'Describe the visible prop, where it sits, and one framing issue. State only visible evidence.',
                                                           'images': [base64.b64encode(source.read_bytes()).decode()]}]}, False))
                for name, payload, structured in tasks[:2] if quick else tasks:
                    print(f'{model} · {name}', flush=True)
                    stored_payload = json.loads(json.dumps(payload))
                    for message in stored_payload['messages']:
                        if 'images' in message:
                            message['images'] = [str(source)]
                    record = {'task': name, 'input': stored_payload, 'schema_valid': None}
                    try:
                        response, metrics = timed_chat(payload, limits)
                        record.update(metrics, output=response)
                        if structured:
                            try:
                                episode = Episode.model_validate_json(response)
                                record['schema_valid'] = True
                                record['word_count'] = sum(len(shot.text.split()) for shot in episode.shots)
                            except ValueError as error:
                                record.update(schema_valid=False, validation_error=str(error)[:600])
                    except (OSError, ValueError, RuntimeError) as error:
                        record['error'] = str(error)[:500]
                    record['resident'] = ollama('/api/ps').get('models', [])
                    results.append(record)
                    all_results[model] = {'inventory': inventory[model], 'tasks': results}
                    output.parent.mkdir(parents=True, exist_ok=True)
                    save_json(output, all_results)
            finally:
                ollama('/api/generate', {'model': model, 'keep_alive': 0, 'stream': False}, timeout=10)


def bench_render(frames, backend, output, samples):
    output.mkdir(parents=True, exist_ok=True)
    limits = Limits(400)
    episode = Episode.model_validate(read_json(ROOT / 'episodes/two-tickets.json'))
    shot = episode.shots[0]
    task = {'width': 1080, 'height': 1920, 'samples': samples, 'frames': frames, 'energy': [0] * frames,
            'setting': episode.setting, 'output': str(output), 'seed': episode.seed, 'shot': shot.model_dump()}
    save_json(output / 'job.json', task)
    args = [tool('blender'), '-b', '-t', '8', '--python-exit-code', '1']
    if backend:
        args += ['--gpu-backend', backend]
    args += ['-P', ROOT / 'blender/scene.py', '--', output / 'job.json']
    with worker_lock():
        start = time.perf_counter()
        command(args, limits, logfile=output / 'blender.log')
    value = {'frames': frames, 'samples': samples, 'backend': backend or 'default',
             'seconds': elapsed(start), 'output': str(output)}
    save_json(output / 'benchmark.json', value)
    print(json.dumps(value, indent=2))


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='task', required=True)
    pull = sub.add_parser('pull')
    pull.add_argument('model', nargs='+')
    model = sub.add_parser('models')
    model.add_argument('model', nargs='+')
    model.add_argument('--quick', action='store_true')
    model.add_argument('--output', type=Path, default=HOME / 'benchmarks/models.json')
    render = sub.add_parser('render')
    render.add_argument('--frames', type=int, default=30)
    render.add_argument('--samples', type=int, default=20)
    render.add_argument('--backend', choices=('opengl', 'vulkan', 'metal'))
    render.add_argument('--output', type=Path, default=HOME / 'benchmarks/render')
    args = parser.parse_args()
    if args.task == 'models':
        bench_models(args.model, args.quick, args.output)
    elif args.task == 'render':
        if not 2 <= args.frames <= 120 or not 1 <= args.samples <= 64:
            parser.error('Benchmark supports 2–120 frames and 1–64 samples')
        bench_render(args.frames, args.backend, args.output.resolve(), args.samples)
    else:
        with worker_lock(), local_writer(Limits(3600)):
            env = os.environ | {'OLLAMA_HOST': '127.0.0.1:11434', 'OLLAMA_NO_CLOUD': '1'}
            for name in args.model:
                if not local_model_tag(name):
                    parser.error('Only local model tags are supported')
                subprocess.run([tool('ollama'), 'pull', name], check=True, env=env)


if __name__ == '__main__':
    main()
