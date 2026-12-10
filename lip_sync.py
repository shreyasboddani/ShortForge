"""Frame-timed expressive mouth cues from measured word intervals and voice RMS.

Grapheme-derived visemes are approximate, not phoneme forced alignment. Energy
comes from the clean voice track and is not inferred from music or effects.
"""
import math
import re
import hashlib
import json
import os
from pathlib import Path
import shutil
import wave


def _shapes(word):
    word=re.sub(r'[^a-z]','',word.lower())
    if not word:
        return ['open']
    shapes=[]
    for token in re.findall(r'th|sh|ch|oo|ee|ou|ow|[a-z]',word):
        shape=('closed' if token in ('m','b','p') else
               'teeth' if token in ('f','v','th') else
               'round' if token in ('o','u','w','oo','ou','ow') else
               'wide' if token in ('e','i','y','ee') else
               'open' if token in ('a',) else 'narrow')
        if not shapes or shapes[-1]!=shape:
            shapes.append(shape)
    return shapes or ['open']


RHUBARB_SHAPES = {'A':(.12,.018), 'B':(.16,.04), 'C':(.20,.075), 'D':(.17,.145),
                  'E':(.13,.10), 'F':(.085,.075), 'G':(.18,.037), 'H':(.15,.062), 'X':(0.,0.)}


def rhubarb_path():
    """Explicit local executable, or automatic PATH discovery; never download."""
    mode=os.getenv('SHORTFORGE_LIP_SYNC','auto').lower()
    if mode not in ('auto','approximate','rhubarb'):
        raise ValueError('SHORTFORGE_LIP_SYNC must be auto, approximate or rhubarb')
    if mode=='approximate':
        return None
    candidate=os.getenv('SHORTFORGE_RHUBARB') or shutil.which('rhubarb')
    if candidate:
        path=Path(candidate).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f'Rhubarb executable not found: {path}')
        return path
    if mode=='rhubarb':
        raise FileNotFoundError('Rhubarb required; configure SHORTFORGE_RHUBARB')
    return None


def lip_signature():
    path=rhubarb_path()
    return [str(path),path.stat().st_size,path.stat().st_mtime_ns] if path else ['approximate-v1']


def parse_rhubarb(data, length, lead):
    """Validate tool output and shift unpadded voice timestamps to the shot timeline."""
    raw=data.get('mouthCues')
    if not isinstance(raw,list) or not raw:
        raise ValueError('Rhubarb returned no mouth cues')
    cues=[]
    previous=0.
    for cue in raw:
        start,end=float(cue['start']),float(cue['end'])
        value=cue['value']
        if (value not in RHUBARB_SHAPES or not math.isfinite(start) or not math.isfinite(end)
                or start<0 or end<=start or abs(start-previous)>.025 or end>length+.025):
            raise ValueError('invalid or noncontiguous Rhubarb mouth cue')
        cues.append([round(start+lead,4),round(min(end,length)+lead,4),value])
        previous=end
    if abs(previous-length)>.04:
        raise ValueError('Rhubarb duration differs from clean voice')
    return cues


def acoustic_mouth(timed, part, first, limits):
    """Cached local audio analysis, independent of camera and other visual edits."""
    if not timed.beat.speech:
        return None
    path=rhubarb_path()
    if path is None:
        return None
    voice=part/'voice.wav'
    if not voice.is_file():
        raise FileNotFoundError(f'Clean voice file missing: {voice}')
    with wave.open(str(voice),'rb') as wav:
        length=wav.getnframes()/wav.getframerate()
    lead=.05 if first else .03
    with voice.open('rb') as file:
        digest=hashlib.file_digest(file,'sha256').hexdigest()
    key=hashlib.sha256(json.dumps([digest,timed.beat.text,lip_signature(),lead]).encode()).hexdigest()
    cache=part/'lip-sync.json'
    if cache.is_file():
        saved=json.loads(cache.read_text(encoding='utf-8'))
        if saved.get('key')==key:
            return parse_rhubarb(saved['output'],length,lead)
    from media import command, save_json
    dialogue=part/'lip-dialogue.txt'
    dialogue.write_text(timed.beat.text,encoding='utf-8')
    output=part/'rhubarb.pending.json'
    output.unlink(missing_ok=True)
    command([path,'--quiet','--recognizer','pocketSphinx','--exportFormat','json',
             '--dialogFile',dialogue,'--output',output,voice],limits,logfile=part/'rhubarb.log')
    raw=json.loads(output.read_text(encoding='utf-8'))
    cues=parse_rhubarb(raw,length,lead)
    save_json(cache,{'key':key,'output':raw})
    output.unlink(missing_ok=True)
    return cues


def compile_mouth(timed, energy=None, acoustic_cues=None):
    # Only explicitly visible speakers animate. The single narrator remains the
    # audio source; a dialogue mouth span is visual reenactment of that narration.
    n=timed.end_frame-timed.start_frame
    if energy is not None and len(energy)!=n:
        raise ValueError('voice energy frame count differs from timed shot')
    result={}
    targets={'closed':(.12,.018),'teeth':(.18,.035),'round':(.095,.105),
             'wide':(.22,.063),'open':(.16,.12),'narrow':(.13,.048)}
    for span in timed.beat.speech:
        cues=result.setdefault(span.cast_id,[[0.,0.,0.] for _ in range(n)])
        for wi in range(span.word_start,span.word_end+1):
            start,end=timed.event_frames(wi,wi)
            shapes=_shapes(timed.words[wi].text)
            for frame in range(start,end):
                fraction=(frame-start+.5)/max(1,end-start)
                shape=shapes[min(len(shapes)-1,int(fraction*len(shapes)))]
                width,height=targets[shape]
                if acoustic_cues is not None:
                    time=(frame+.5)/30
                    symbol=next((value for a,b,value in acoustic_cues if a<=time<b),'X')
                    if symbol=='X':
                        continue
                    width,height=RHUBARB_SHAPES[symbol]
                amplitude=float(energy[frame-timed.start_frame]) if energy is not None else .65
                if not math.isfinite(amplitude):
                    raise ValueError('invalid voice energy')
                amplitude=max(0.,min(1.,amplitude))
                if amplitude<.035:
                    continue
                # Preserve consonant closures; other shapes scale with voice amplitude.
                cues[frame-timed.start_frame]=[width,height*(.35+.65*math.sqrt(amplitude)),1.]
    for cues in result.values():
        original=[c[:] for c in cues]
        for i in range(1,len(cues)-1):
            prev,current,nxt=original[i-1:i+2]
            if all(c[2] for c in (prev,current,nxt)) and current[1]>.025:
                cues[i][:2]=[.18*prev[k]+.64*current[k]+.18*nxt[k] for k in (0,1)]
    return result
