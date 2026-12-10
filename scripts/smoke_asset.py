"""Create and render a tiny original GLB fixture; never use the user's asset cache."""
import argparse
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def make_cube(path):
    # A unit cube centered at the GLB root. Original test geometry, no external resources.
    vertices=[(-.5,-.5,-.5),(.5,-.5,-.5),(.5,.5,-.5),(-.5,.5,-.5),
              (-.5,-.5,.5),(.5,-.5,.5),(.5,.5,.5),(-.5,.5,.5)]
    indices=[0,2,1,0,3,2,4,5,6,4,6,7,0,1,5,0,5,4,3,7,6,3,6,2,
             0,4,7,0,7,3,1,2,6,1,6,5]
    v=b''.join(struct.pack('<3f',*p) for p in vertices)
    ix=struct.pack('<'+'H'*len(indices),*indices)
    binary=v+ix
    binary+=b'\0'*((-len(binary))%4)
    gltf={'asset':{'version':'2.0','generator':'ShortForge original test fixture'},
          'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0}],
          'meshes':[{'primitives':[{'attributes':{'POSITION':0},'indices':1,'material':0}]}],
          'materials':[{'pbrMetallicRoughness':{'baseColorFactor':[.98,.68,.10,1.],
                                                'metallicFactor':0.,'roughnessFactor':.7},'doubleSided':True}],
          'buffers':[{'byteLength':len(binary)}],
          'bufferViews':[{'buffer':0,'byteOffset':0,'byteLength':len(v),'target':34962},
                         {'buffer':0,'byteOffset':len(v),'byteLength':len(ix),'target':34963}],
          'accessors':[{'bufferView':0,'componentType':5126,'count':8,'type':'VEC3',
                        'min':[-.5,-.5,-.5],'max':[.5,.5,.5]},
                       {'bufferView':1,'componentType':5123,'count':len(indices),'type':'SCALAR',
                        'min':[0],'max':[7]}]}
    raw=json.dumps(gltf,separators=(',',':')).encode()
    raw+=b' '*((-len(raw))%4)
    body=struct.pack('<I4s',len(raw),b'JSON')+raw+struct.pack('<I4s',len(binary),b'BIN\0')+binary
    path.write_bytes(struct.pack('<4sII',b'glTF',2,len(body)+12)+body)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preset',default='preview',choices=('preview','fast','balanced','premium'))
    args=parser.parse_args()
    from asset_library import register
    with TemporaryDirectory(prefix='shortforge-asset-smoke-') as temp:
        work=Path(temp)
        cube=work/'cube.glb'
        make_cube(cube)
        library=work/'library'
        register('smoke_cube',cube,'original','urn:shortforge:original:smoke_cube',
                 tags=['cube','note'],root=library,confirm_cc0=True)
        fixture=ROOT/'tests/fixtures/manifest-v2-porch.json'
        manifest=json.loads(fixture.read_text(encoding='utf-8'))
        prop=next(p for p in manifest['props'] if p['id']=='note')
        for state in prop['states'].values():
            for piece in state:
                piece.update(shape='asset',asset_id='smoke_cube')
        sample=work/'asset.json'
        sample.write_text(json.dumps(manifest),encoding='utf-8')
        env=os.environ.copy()
        env['SHORTFORGE_ASSET_LIBRARY']=str(library)
        subprocess.run([sys.executable,str(ROOT/'render_spike.py'),str(sample),
                        '--timing',str(ROOT/'tests/fixtures/manifest-v2-porch-timing.json'),
                        '--preset',args.preset],env=env,cwd=ROOT,check=True,timeout=1800)


if __name__=='__main__':
    main()
