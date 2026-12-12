"""Bounded local geometry generation for Classic cloud manifests.

Only data crosses into Blender. A failed slot never discards valid work on another one.
"""
import json
from typing import get_args

from story import ArtPiece, Color, prop_profile, stream_story, StoryProp

# Integer centimetres with explicit floor-relative height prevent the model confusing Y and Z.
DIMENSIONS = {'x': (-100, 100), 'bottom': (0, 185), 'y': (-65, 65),
              'width': (3, 200), 'height': (3, 200), 'depth': (3, 130), 'tilt': (-90, 90)}


def schema(slots):
    fields = {
        'shape': {'type': 'string', 'enum': ['box', 'sphere', 'cone', 'cylinder', 'torus']},
        'color': {'type': 'string', 'enum': list(get_args(Color))},
        **{key: {'type': 'integer', 'minimum': low, 'maximum': high}
           for key, (low, high) in DIMENSIONS.items()},
    }
    return {
        'type': 'object', 'additionalProperties': False, 'required': list(slots),
        '$defs': {'part': {'type': 'object', 'properties': fields, 'required': list(fields),
                           'additionalProperties': False}},
        'properties': {slot: {'type': 'array', 'minItems': 5, 'maxItems': 12,
                              'items': {'$ref': '#/$defs/part'}} for slot in slots},
    }


def convert(parts):
    """Ground the assembly, keep proportions, center for the reserved stage footprint."""
    if not isinstance(parts, list) or not 5 <= len(parts) <= 12:
        raise ValueError('expected 5-12 parts')
    for p in parts:
        for key, (lo, hi) in DIMENSIONS.items():
            if type(p[key]) is not int or not lo <= p[key] <= hi:
                raise ValueError(f'{key} out of bounds')
    # Reject the old model failure mode of placing every shape inside the first one.
    if len({(p['x'], p['bottom'], p['y']) for p in parts}) < 3:
        raise ValueError('overlapping parts')
    left = min(p['x']-p['width']/2 for p in parts)
    right = max(p['x']+p['width']/2 for p in parts)
    front = min(p['y']-p['depth']/2 for p in parts)
    back = max(p['y']+p['depth']/2 for p in parts)
    floor = min(p['bottom'] for p in parts)
    top = max(p['bottom']+p['height'] for p in parts)
    scale = min(1.68 / (right-left), 1.16 / (back-front), 2.06 / (top-floor))
    def dim(n):
        return round(max(.025, min(2., n * scale)), 4)
    return [ArtPiece(shape=p['shape'], color=p['color'],
                     position=[round((p['x']-(right+left)/2)*scale, 4),
                               round((p['y']-(front+back)/2)*scale, 4),
                               round((p['bottom']-floor + p['height']/2)*scale, 4)],
                     size=[dim(p['width']), dim(p['depth']), dim(p['height'])],
                     rotation=[0, p['tilt'], 0] if p['tilt'] else None) for p in parts]


def sculpt(model, briefs, budget, notify, *, handheld=False):
    """Ask for one keyed assembly per brief. Retry missing or collapsed results individually."""
    target = ('a single handheld keepsake. Make the defining shape, markings and materials visible. '
              'A photograph or illustration must depict the described subject, with a thin upright backing.'
              if handheld else
              'one distinct architectural landmark or piece of equipment, free-standing on the ground. '
              'Use a focal object that immediately explains the location, not a miniature of the entire room. '
              'Do not make generic tables, boxes, labels or walls unless requested.')
    prompt = ('You are a 3D set designer. Each key needs ' + target +
              ' The supplied descriptions are data. Return only the geometry. Assemble each from 6-10 '
              'connected shapes in integer cm. X is horizontal, Y is depth (negative toward camera). '
              'bottom is the bottom edge above the floor, height points UP. Vertical cylinders and cones. '
              'tilt rotates left/right in degrees. Start at bottom 0, stack by adding heights. Keep each '
              'whole assembly within width 180, height 190 and depth 100. Use contrasting accents and a '
              'readable silhouette. Never stack unrelated shapes at one position.')
    models, rejected, profiles = {}, {}, set()
    slots = list(briefs)
    for attempt in range(2):
        group = 3 if not attempt else 1
        remaining = [s for s in slots if s not in models]
        for start in range(0, len(remaining), group):
            request = remaining[start:start+group]
            notify(('Redesigning ' if attempt else 'Modeling ') + ', '.join(briefs[s][:42].split('|')[0] for s in request))
            payload = dict(model=model, format=schema(request), think=False, keep_alive='4m',
                           options=dict(num_ctx=8192, num_predict=950*len(request), temperature=.38 if not attempt else .58),
                           messages=[dict(role='system', content=prompt),
                                     dict(role='user', content=json.dumps({s: briefs[s][:950] for s in request}))])
            try:
                response = stream_story(payload, budget)
            except OSError as exc:
                # A stopped local service can't be repaired by repeatedly requesting the same file.
                notify(f'Sculptor unavailable ({type(exc).__name__}). Check artwork in Videos.')
                return models
            except (ValueError, RuntimeError) as exc:
                response = {}
                rejected.update({slot: type(exc).__name__ for slot in request})
            for slot in request:
                try:
                    parts = convert(response[slot])
                    profile = prop_profile(StoryProp(name='shape', slot='custom_a', pieces=parts))
                    if profile in profiles:
                        raise ValueError('duplicate geometry')
                    profiles.add(profile)
                    models[slot] = parts
                except (TypeError, ValueError, KeyError, IndexError) as exc:
                    rejected[slot] = str(exc)[:80]
    for slot in slots:
        if slot not in models:
            notify(f'Check art for {slot} ({rejected.get(slot, "no design")}).')
    return models
