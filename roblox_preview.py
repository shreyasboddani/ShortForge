"""Local Studio preview bridge. No account credentials, publishing or screen recording."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import secrets

from shot_manifest import CloudManifestV2, Word, compile_timeline
from render_backend import prepared_beat


def pieces_for_shot(manifest,beat):
    scene=next(s for s in manifest.sets if s.id==beat.set_id)
    visible={a.cast_id for a in beat.actors}
    objects={p.object_id for p in scene.objects+beat.objects}
    yield from scene.pieces
    for actor in manifest.cast:
        if actor.id in visible:
            yield from actor.accessories
            yield from actor.face_details
            # Studio hair comes from the R15 description; custom authored hair
            # may be supplied only when no native hair asset was requested.
            if actor.roblox_hair_id is None:
                yield from actor.hair
    for p in manifest.props:
        if p.id in objects:
            for pieces in p.states.values():
                yield from pieces
    for effect in beat.effects:
        yield from effect.pieces


def build_bundle(manifest,words,audio_seconds):
    timeline=compile_timeline(manifest,words,audio_seconds=audio_seconds)
    allowed={'box','sphere','cylinder','roblox_asset'}
    for b in timeline:
        for p in pieces_for_shot(manifest,b.beat):
            if p.shape not in allowed:
                raise ValueError(f'{b.beat.id}: Studio preview does not support {p.shape}; author a native approved template or supported primitive')
    return {'version':1,'fps':30,'studs_per_meter':3.,'manifest':manifest.model_dump(mode='json'),
            'timeline':[prepared_beat(manifest,b) for b in timeline],
            'capture_status':'preview only; not frame-verified production output'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path)
    p.add_argument('--timing',type=Path,required=True)
    p.add_argument('--port',type=int,default=8765)
    args=p.parse_args()
    manifest=CloudManifestV2.model_validate_json(args.manifest.read_text(encoding='utf-8'))
    alignment=json.loads(args.timing.read_text(encoding='utf-8'))
    bundle=build_bundle(manifest,[Word.model_validate(w) for w in alignment['words']],alignment['audio_seconds'])
    payload=json.dumps(bundle,ensure_ascii=False,separators=(',',':')).encode()
    token=secrets.token_urlsafe(24)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path!='/preview' or not secrets.compare_digest(self.headers.get('X-ShortForge-Token',''),token):
                self.send_error(403)
                return
            self.send_response(200)
            self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(payload)))
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            self.wfile.write(payload)

    with HTTPServer(('127.0.0.1',args.port),Handler) as server:
        print(f'Studio preview URL: http://127.0.0.1:{args.port}/preview',flush=True)
        print(f'One-session token: {token}',flush=True)
        print('Open a disposable local Studio place. Connect via the ShortForge plugin. Ctrl+C stops the server.',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass


if __name__=='__main__':
    main()
