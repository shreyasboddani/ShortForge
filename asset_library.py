"""Explicit, licensed local GLB asset library. No arbitrary network downloads.

Discovery and approval are distinct: search metadata, download a suitable CC0
model from the official source, then register its local, self-contained GLB.
Rendering resolves an exact registered ID and verified digest, never a guess.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
from urllib.parse import urlparse
from urllib.request import Request, urlopen

MAX_GLB = 128 * 1024 * 1024
MAX_CATALOG = 16 * 1024 * 1024
SOURCES = {
    'kenney': ('kenney.nl', 'https://kenney.nl/assets'),
    'polyhaven': ('polyhaven.com', 'https://polyhaven.com/models'),
    'quaternius': ('quaternius.com', 'https://quaternius.com/'),
    'original': ('', 'Self-authored CC0 model'),
}


def home():
    from media import HOME
    override=os.getenv('SHORTFORGE_ASSET_LIBRARY')
    return Path(override).expanduser().resolve() if override else HOME / 'asset-library'


def _id(value):
    if not re.fullmatch(r'[a-z][a-z0-9_-]{0,79}', value):
        raise ValueError('asset ID must be a lowercase stable identifier')
    return value


def _digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def validate_glb(path):
    """Reject external references, non-GLB payloads and oversized assets."""
    path=Path(path)
    size=path.stat().st_size
    if size < 20 or size > MAX_GLB or path.suffix.lower() != '.glb':
        raise ValueError('expected a self-contained GLB <= 128 MiB')
    with path.open('rb') as f:
        magic, version, length=struct.unpack('<4sII',f.read(12))
        json_size, chunk=struct.unpack('<I4s',f.read(8))
        if magic!=b'glTF' or version!=2 or length!=size or chunk!=b'JSON' or json_size>MAX_CATALOG or json_size>size-20:
            raise ValueError('invalid GLB v2 header')
        data=json.loads(f.read(json_size).decode('utf-8').rstrip(' \0'))
    if not isinstance(data,dict) or data.get('asset',{}).get('version')!='2.0' or not data.get('meshes'):
        raise ValueError('GLB must contain a glTF 2.0 mesh')
    # Only embedded resources; no URI resolution or arbitrary extensions.
    def walk(node):
        if isinstance(node,dict):
            if 'uri' in node or 'extensions' in node:
                raise ValueError('GLB external resources/extensions are not allowed; export a standard embedded GLB')
            for value in node.values():
                walk(value)
        elif isinstance(node,list):
            for value in node:
                walk(value)
    walk(data)
    if data.get('extensionsRequired') or data.get('extensionsUsed'):
        raise ValueError('unsupported glTF extension; re-export as standard GLB')
    if data.get('animations') or data.get('skins'):
        raise ValueError('register static meshes only; avatars and animation use the authored rig')
    return size


def read_registry(root=None):
    root=Path(root or home())
    path=root/'registry.json'
    if not path.is_file():
        return {}
    data=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data,dict):
        raise ValueError('invalid asset registry')
    return data


def _source(provider,url):
    if provider not in SOURCES:
        raise ValueError('unsupported asset provider')
    if provider=='original':
        if not re.fullmatch(r'urn:shortforge:original:[a-z0-9_-]+',url):
            raise ValueError('self-authored models need an explicit urn:shortforge:original:<id> source')
        return url
    parsed=urlparse(url)
    domain=SOURCES[provider][0]
    if parsed.scheme!='https' or parsed.hostname not in (domain,'www.'+domain) or parsed.username or parsed.password:
        raise ValueError('source must be an official HTTPS asset page')
    return url


def register(asset_id,path,provider,source_url,tags=(),*,root=None,confirm_cc0=False):
    asset_id=_id(asset_id)
    if not confirm_cc0:
        raise ValueError('verify the particular asset is CC0 and explicitly confirm before registration')
    _source(provider,source_url)
    src=Path(path).resolve()
    validate_glb(src)
    digest=_digest(src)
    root=Path(root or home())
    root.mkdir(parents=True,exist_ok=True)
    registry=read_registry(root)
    if asset_id in registry and registry[asset_id].get('sha256')!=digest:
        raise ValueError('asset ID already points to different bytes; use a new ID')
    target=root/(digest+'.glb')
    if not target.is_file():
        tmp=root/(digest+'.pending')
        shutil.copyfile(src,tmp)
        if _digest(tmp)!=digest:
            tmp.unlink(missing_ok=True)
            raise ValueError('asset changed during copy')
        tmp.replace(target)
    if _digest(target)!=digest:
        raise ValueError('asset cache digest mismatch')
    registry[asset_id]={'sha256':digest,'provider':provider,'source':source_url,
                        'license':'CC0-1.0','tags':sorted(set(str(t).lower().strip() for t in tags if str(t).strip()))}
    pending=root/'registry.tmp'
    pending.write_text(json.dumps(registry,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    pending.replace(root/'registry.json')
    return registry[asset_id]


def resolve(asset_ids,root=None):
    root=Path(root or home()).resolve()
    entries=read_registry(root)
    result={}
    for asset_id in sorted(set(asset_ids)):
        _id(asset_id)
        entry=entries.get(asset_id)
        if not isinstance(entry,dict):
            raise ValueError(f'asset {asset_id!r} is not registered; use asset_library.py or explicit primitives')
        digest=entry.get('sha256','')
        if not re.fullmatch(r'[0-9a-f]{64}',digest) or entry.get('license')!='CC0-1.0':
            raise ValueError(f'invalid approved asset entry {asset_id}')
        _source(entry.get('provider'),entry.get('source',''))
        path=(root/(digest+'.glb')).resolve()
        if path.parent!=root or not path.is_file() or _digest(path)!=digest:
            raise ValueError(f'asset {asset_id!r} missing or changed; register the verified original')
        validate_glb(path)
        result[asset_id]={'path':str(path),'sha256':digest,'license':entry['license'],
                          'source':entry['source']}
    return result


def ids_for_shot(manifest,beat):
    scene=next(s for s in manifest.sets if s.id==beat.set_id)
    visible={a.cast_id for a in beat.actors}
    objects={p.object_id for p in scene.objects+beat.objects}
    groups=[scene.pieces]
    for a in manifest.cast:
        if a.id in visible:
            groups.extend([a.hair,a.accessories,a.face_details])
    for p in manifest.props:
        if p.id in objects:
            groups.extend(p.states.values())
    groups.extend(e.pieces for e in beat.effects)
    return {p.asset_id for group in groups for p in group if p.asset_id is not None}


def prompt_inventory(root=None, limit=100):
    entries=read_registry(root)
    return [{'id':key,'tags':entry.get('tags',[]),'license':entry.get('license')}
            for key,entry in sorted(entries.items())[:limit] if entry.get('license')=='CC0-1.0']


def search_local(query,root=None):
    terms=set(re.findall(r'[a-z0-9]+',query.lower()))
    scored=[]
    for key,entry in read_registry(root).items():
        words=set(re.findall(r'[a-z0-9]+',' '.join([key,*entry.get('tags',[])]).lower()))
        score=len(words&terms)
        if score:
            scored.append((score,key,entry))
    return [{'id':key,**entry} for _,key,entry in sorted(scored,key=lambda row:(-row[0],row[1]))]


def discover_polyhaven(query,limit=12):
    """Metadata only. Explicit opt-in online query; no asset downloads."""
    req=Request('https://api.polyhaven.com/assets?t=models',headers={'User-Agent':'ShortForge-AssetBrowser/1.0'})
    with urlopen(req,timeout=15) as response:
        if urlparse(response.geturl()).hostname!='api.polyhaven.com':
            raise ValueError('unexpected catalog redirect')
        raw=response.read(MAX_CATALOG+1)
    if len(raw)>MAX_CATALOG:
        raise ValueError('asset catalog exceeds size limit')
    data=json.loads(raw)
    terms=set(re.findall(r'[a-z0-9]+',query.lower()))
    matches=[]
    for key,entry in data.items():
        if not isinstance(entry,dict) or not re.fullmatch(r'[a-zA-Z0-9_-]+',key):
            continue
        words=set(re.findall(r'[a-z0-9]+',json.dumps([key,entry.get('name'),entry.get('tags'),entry.get('categories')]).lower()))
        score=len(terms&words)
        if score:
            matches.append((score,key,entry.get('name',key)))
    return {'credit':'Powered by Poly Haven — https://polyhaven.com/',
            'results':[{'source':'https://polyhaven.com/a/'+key,'name':name,'license':'CC0 (verify asset page)'}
                       for _,key,name in sorted(matches,key=lambda row:(-row[0],row[1]))[:limit]]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    s=sub.add_parser('search')
    s.add_argument('query')
    s.add_argument('--online',action='store_true')
    a=sub.add_parser('register')
    a.add_argument('id')
    a.add_argument('file',type=Path)
    a.add_argument('--provider',choices=tuple(SOURCES),required=True)
    a.add_argument('--source',required=True)
    a.add_argument('--tags',nargs='*',default=[])
    a.add_argument('--confirm-cc0',action='store_true')
    args=p.parse_args()
    if args.cmd=='search':
        result={'local':search_local(args.query),
                'official_sources':{key:url for key,(_,url) in SOURCES.items() if key!='original'}}
        if args.online:
            result['online']=discover_polyhaven(args.query)
    else:
        result=register(args.id,args.file,args.provider,args.source,args.tags,confirm_cc0=args.confirm_cc0)
    print(json.dumps(result,indent=2,ensure_ascii=False))


if __name__=='__main__':
    main()
