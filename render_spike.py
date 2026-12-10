"""Local isolated strict Blender visual and voice smoke. Never enqueue or publish."""
import argparse
import json
import shutil
from pathlib import Path
from tempfile import mkdtemp

from shot_manifest import CloudManifestV2, Word, compile_timeline


def main():
    from media import HOME,ROOT,Limits,command,gpu_args,tool,render_episode,save_json
    from render_backend import compile_cloud_manifest,prepared_beat
    from asset_library import ids_for_shot,resolve
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--timing',type=Path)
    mode.add_argument('--voice',action='store_true')
    p.add_argument('--vision',action='store_true')
    p.add_argument('--stills',action='store_true',help='One representative frame per beat, geometry only')
    p.add_argument('--require-framing',action='store_true',help='Fail when any required face, hand, prop or label leaves frame')
    p.add_argument('--preset',choices=('preview','fast','balanced','premium'),default='preview')
    args=p.parse_args()
    if args.stills and args.voice:p.error('--stills requires --timing')
    if args.vision and not args.voice:p.error('--vision requires --voice')
    manifest=CloudManifestV2.model_validate_json(args.manifest.read_text(encoding='utf-8'))
    base=HOME/'render-spikes';base.mkdir(parents=True,exist_ok=True)
    out=Path(mkdtemp(prefix='strict-blender-',dir=base));limits=Limits(1800)
    if args.voice:
        episode,_=compile_cloud_manifest(manifest,'block_story',120,(),'coast')
        render_episode(episode,out,args.preset,'cpu',limits,print)
        if args.vision:
            from checks import check_manifest_stills
            check_manifest_stills(manifest,out,limits,print)
        print(out/'episode.mp4');return
    alignment=json.loads(args.timing.read_text(encoding='utf-8'))
    timed=compile_timeline(manifest,[Word.model_validate(w) for w in alignment['words']],audio_seconds=alignment['audio_seconds'])
    from media import PRESETS
    width,height,samples=PRESETS[args.preset]
    all_frames=out/'frames';all_frames.mkdir()
    current=1
    failures=[]
    for i,b in enumerate(timed):
        folder=out/f'shot-{i+1:02}';folder.mkdir()
        count=b.end_frame-b.start_frame
        pick=max(1,count//2)
        payload={'manifest':manifest.model_dump(mode='json'),'timed':prepared_beat(manifest,b),
                 'assets':resolve(ids_for_shot(manifest,b.beat)),'width':width,'height':height,
                 'samples':samples,'start':pick if args.stills else 1,'end':pick if args.stills else count,'output':str(folder)}
        job=folder/'job.json';save_json(job,payload)
        command([tool('blender'),*gpu_args(),'-b','-t','8','--python-exit-code','1','-P',ROOT/'blender/strict.py','--',job],limits,logfile=folder/'render.log')
        diagnostics=json.loads((folder/'strict-diagnostics.json').read_text(encoding='utf-8'))
        if args.require_framing:
            failures.extend(f"{b.beat.id}: {issue['code']} {issue['detail']}" for issue in diagnostics['issues'] if issue['code'].startswith('framing_'))
        frames=sorted(folder.glob('frame-*.jpg'))
        if len(frames)!=(1 if args.stills else count):raise RuntimeError(f'Wrong frame count: {folder}')
        for image in frames:
            shutil.copyfile(image,all_frames/f'frame-{current:04}.jpg');current+=1
        print(folder,flush=True)
    if failures:
        print(all_frames)
        raise RuntimeError('Framing gate failed: '+'; '.join(failures))
    if args.stills:
        print(all_frames);return
    command([tool('ffmpeg'),'-hide_banner','-v','error','-framerate','30','-i',all_frames/'frame-%04d.jpg',
             '-c:v','libx264','-pix_fmt','yuv420p',out/'preview.mp4'],limits)
    print(out/'preview.mp4')


if __name__=='__main__':
    main()
