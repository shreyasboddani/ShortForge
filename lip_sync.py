"""Frame-timed expressive mouth cues from measured word intervals and voice RMS.

Grapheme-derived visemes are approximate, not phoneme forced alignment. Energy
comes from the clean voice track and is not inferred from music or effects.
"""
import math
import re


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


def compile_mouth(timed, energy=None):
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
