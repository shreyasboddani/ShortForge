"""Strict, opt-in staging contract. No legacy shot or world inference."""
from typing import Annotated, Literal
from math import ceil, isfinite
from pydantic import BaseModel, ConfigDict, Field, model_validator

FPS = 30
ID = Annotated[str, Field(min_length=1, pattern=r'^[a-z][a-z0-9_-]*$')]
Text = Annotated[str, Field(min_length=1)]
Color = Annotated[str, Field(pattern=r'^#[0-9a-fA-F]{6}$')]
Vec = Annotated[list[float], Field(min_length=3, max_length=3)]


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False, strict=True)


class Piece(Strict):
    shape: Literal['box', 'sphere', 'cylinder', 'cone', 'capsule', 'torus', 'asset', 'kit', 'roblox_asset']
    position: Vec
    size: Vec
    rotation_degrees: Vec
    color: Color
    roughness: Annotated[float, Field(ge=0, le=1)] = .65
    metallic: Annotated[float, Field(ge=0, le=1)] = 0.0
    emission: Annotated[float, Field(ge=0, le=4)] = 0.0
    asset_id: ID | None = None
    kit_id: ID | None = None
    roblox_asset_id: ID | None = None
    kit_color: Literal['white','cream','gray','black','red','orange','yellow','green','teal','blue','navy','purple','pink','brown','wood','gold'] = 'wood'
    kit_text: str = ''
    solid: bool = False

    @model_validator(mode='after')
    def positive(self):
        if (self.shape == 'asset') != (self.asset_id is not None):
            raise ValueError('asset shape requires a registered asset_id, primitives cannot specify an asset_id')
        if (self.shape == 'kit') != (self.kit_id is not None):
            raise ValueError('kit shape requires an exact Blender kit_id')
        if self.kit_id is not None:
            from native_kit import NATIVE_KIT
            if self.kit_id not in NATIVE_KIT:
                raise ValueError(f'unknown native kit ID: {self.kit_id}')
        if (self.shape == 'roblox_asset') != (self.roblox_asset_id is not None):
            raise ValueError('roblox_asset shape requires an exact approved Studio template ID')
        if self.shape in ('kit','asset','roblox_asset') and self.solid:
            raise ValueError('kit/asset solids require explicit collision_boxes')
        if min(self.size) <= 0:
            raise ValueError('piece size must be positive')
        return self


class Avatar(Strict):
    id: ID
    name: Annotated[str, Field(min_length=1, max_length=44)]
    body: Text
    skin: Color
    hair: list[Piece]
    face: Text
    shirt: Color
    pants: Color
    shoes: Color
    accessories: list[Piece]
    body_scale: Annotated[float, Field(ge=.65, le=1.35)] = 1.0
    head_scale: Annotated[float, Field(ge=.75, le=1.25)] = 1.0
    eye_color: Color = '#29232b'
    face_details: list[Piece] = Field(default_factory=list)
    hair_style: Literal['custom','curls','cap','swept','long','beanie','ponytail','hood','bun','bob','mohawk','fedora','spiky'] = 'custom'
    hair_color: Color = '#392b26'
    roblox_shirt_id: Annotated[int, Field(gt=0)] | None = None
    roblox_pants_id: Annotated[int, Field(gt=0)] | None = None
    roblox_face_id: Annotated[int, Field(gt=0)] | None = None
    roblox_hair_id: Annotated[int, Field(gt=0)] | None = None
    roblox_animation_ids: dict[Literal['idle','walk','run'], Annotated[int, Field(gt=0)]] = Field(default_factory=dict)


class Object(Strict):
    id: ID
    description: Text
    states: dict[ID, Annotated[list[Piece], Field(min_length=1)]]

    @model_validator(mode='after')
    def has_states(self):
        if not self.states:
            raise ValueError('object needs at least one geometry state')
        return self


class Placement(Strict):
    object_id: ID
    state: ID
    position: Vec
    rotation_degrees: Vec


class CollisionBox(Strict):
    # World-space axis-aligned bounds of solid obstacles; floors are not obstacles.
    minimum: Vec
    maximum: Vec

    @model_validator(mode='after')
    def nonempty(self):
        if any(a >= b for a, b in zip(self.minimum, self.maximum)):
            raise ValueError('collision box minimum must be below maximum on each axis')
        return self


class Set(Strict):
    id: ID
    place: Text
    layout: Text
    background: Color
    lighting: Color
    pieces: Annotated[list[Piece], Field(min_length=1)]
    objects: list[Placement]
    collision_boxes: list[CollisionBox] = Field(default_factory=list)
    light_style: Literal['daylight','interior','golden_hour','night','overcast'] = 'daylight'
    light_direction_degrees: Annotated[float, Field(ge=-180, le=180)] = -40.
    surface_detail: bool = True


class Actor(Strict):
    cast_id: ID
    position: Vec
    facing_degrees: float
    expression: Literal['neutral', 'happy', 'sad', 'angry', 'scared', 'surprised', 'worried', 'determined', 'smirk', 'curious']
    left_hand: ID | None
    right_hand: ID | None
    initial_joints: dict[Literal['head', 'torso', 'left_arm', 'right_arm', 'left_elbow', 'right_elbow',
                                 'left_wrist', 'right_wrist', 'left_leg', 'right_leg', 'left_knee',
                                 'right_knee', 'left_ankle', 'right_ankle'], Vec] = Field(default_factory=dict)


class Action(Strict):
    actor_id: ID
    description: Text
    target_id: ID | None
    word_start: Annotated[int, Field(ge=0)]
    word_end: Annotated[int, Field(ge=0)]
    end_position: Vec | None
    end_facing_degrees: float | None
    # Explicit joint rotations, relative to initial pose. No prose-to-motion guessing.
    joints: dict[Literal['head', 'torso', 'left_arm', 'right_arm', 'left_elbow', 'right_elbow',
                         'left_wrist', 'right_wrist', 'left_leg', 'right_leg', 'left_knee',
                         'right_knee', 'left_ankle', 'right_ankle'], Vec]
    motion: Literal['pose', 'walk', 'run'] = 'pose'
    stride: Annotated[float, Field(gt=0, le=1.5)] = .55
    avoid_collisions: bool = True
    waypoints: list[Vec] = Field(default_factory=list)
    follow_heading: bool = True
    reach_hand: Literal['left', 'right'] | None = None
    reach_point: Vec | None = None
    reach_pole: Vec = Field(default_factory=lambda: [0., -1., 0.])


class Camera(Strict):
    shot_type: Literal['wide', 'medium', 'close', 'insert', 'pov']
    subject_id: ID
    angle: Text
    position: Vec
    look_at: Vec
    fov_degrees: Annotated[float, Field(gt=1, lt=150)]
    end_position: Vec | None
    end_look_at: Vec | None
    mask: Literal['none', 'keyhole']
    framing: Literal['authored','fit'] = 'authored'
    required_ids: list[ID] = Field(default_factory=list)
    max_fit_fov: Annotated[float, Field(gt=1, lt=150)] = 65.

    @model_validator(mode='after')
    def valid_view(self):
        # The view vector is linear throughout a move; check its closest point to zero.
        start = [b - a for a, b in zip(self.position, self.look_at)]
        end = [b - a for a, b in zip(self.end_position or self.position, self.end_look_at or self.look_at)]
        delta = [b - a for a, b in zip(start, end)]
        norm = sum(v*v for v in delta)
        t = max(0., min(1., -sum(a*b for a, b in zip(start, delta)) / norm)) if norm else 0.
        if sum((a+t*b)**2 for a, b in zip(start, delta)) < 1e-8:
            raise ValueError('camera cannot look at its own position during the move')
        if len(set(self.required_ids)) != len(self.required_ids):
            raise ValueError('duplicate required framing ID')
        if self.framing == 'fit' and (self.mask != 'none' or self.max_fit_fov < self.fov_degrees):
            raise ValueError('fit needs no mask and max_fit_fov >= fov_degrees')
        if self.mask == 'keyhole' and self.shot_type != 'pov':
            raise ValueError('keyhole mask requires POV')
        return self


class Label(Strict):
    cast_id: ID
    text: Text
    color: Color
    word_start: Annotated[int, Field(ge=0)]
    word_end: Annotated[int, Field(ge=0)]


class Effect(Strict):
    description: Text
    pieces: Annotated[list[Piece], Field(min_length=1)]
    word_start: Annotated[int, Field(ge=0)]
    word_end: Annotated[int, Field(ge=0)]


class StateChange(Strict):
    object_id: ID
    state: ID
    word_index: Annotated[int, Field(ge=0)]


class HandChange(Strict):
    object_id: ID
    cast_id: ID | None
    hand: Literal['left', 'right'] | None
    position: Vec
    rotation_degrees: Vec
    word_index: Annotated[int, Field(ge=0)]


class PropMove(Strict):
    object_id: ID
    word_start: Annotated[int, Field(ge=0)]
    word_end: Annotated[int, Field(ge=0)]
    end_position: Vec
    end_rotation_degrees: Vec


class Speech(Strict):
    cast_id: ID
    word_start: Annotated[int, Field(ge=0)]
    word_end: Annotated[int, Field(ge=0)]


class Beat(Strict):
    id: ID
    text: Annotated[str, Field(min_length=1, max_length=188)]
    set_id: ID
    actors: list[Actor]
    objects: list[Placement]
    actions: list[Action]
    camera: Camera
    labels: list[Label]
    effects: list[Effect]
    state_changes: list[StateChange]
    hand_changes: list[HandChange] = Field(default_factory=list)
    prop_moves: list[PropMove] = Field(default_factory=list)
    retry_camera: Camera | None = None
    speech: list[Speech] = Field(default_factory=list)


def index(items, label):
    result = {item.id: item for item in items}
    if len(result) != len(items):
        raise ValueError(f'duplicate {label} ID')
    return result


class CloudManifestV2(Strict):
    schema_version: Literal[2]
    title: Annotated[str, Field(min_length=1, max_length=44)]
    logline: Annotated[str, Field(min_length=12, max_length=220)]
    script: Text
    narrator_id: ID
    cast: Annotated[list[Avatar], Field(min_length=1)]
    sets: Annotated[list[Set], Field(min_length=1)]
    props: list[Object]
    beats: Annotated[list[Beat], Field(min_length=1, max_length=100)]

    @model_validator(mode='after')
    def references(self):
        if self.title != self.title.strip() or self.logline != self.logline.strip():
            raise ValueError('title and logline cannot have surrounding whitespace')
        cast = index(self.cast, 'cast')
        sets = index(self.sets, 'set')
        props = index(self.props, 'prop')
        index(self.beats, 'beat')
        if set(cast) & set(props):
            raise ValueError('cast and prop IDs must be disjoint')
        if self.narrator_id not in cast:
            raise ValueError('unknown narrator ID')
        if ' '.join(self.script.split()) != ' '.join(
                word for beat in self.beats for word in beat.text.split()):
            raise ValueError('beat text must cover script exactly in order')

        def placement(p, context):
            if p.object_id not in props or p.state not in props[p.object_id].states:
                raise ValueError(f'{context}: unknown prop or state {p.object_id}/{p.state}')

        for scene in self.sets:
            ids = [p.object_id for p in scene.objects]
            if len(ids) != len(set(ids)):
                raise ValueError(f'{scene.id}: duplicate set object')
            for p in scene.objects:
                placement(p, scene.id)
        for beat in self.beats:
            def require(ok, message):
                if not ok:
                    raise ValueError(f'{beat.id}: {message}')
            require(beat.set_id in sets, 'unknown set')
            actor_ids = [a.cast_id for a in beat.actors]
            require(len(set(actor_ids)) == len(actor_ids), 'duplicate actor')
            require(set(actor_ids) <= cast.keys(), 'unknown actor')
            objects = sets[beat.set_id].objects + beat.objects
            for p in objects:
                placement(p, beat.id)
            object_ids = [p.object_id for p in objects]
            require(len(set(object_ids)) == len(object_ids), 'duplicate object placement')
            hands = [p for a in beat.actors for p in (a.left_hand, a.right_hand) if p is not None]
            require(len(set(hands)) == len(hands), 'prop held by multiple hands')
            require(set(hands) <= set(object_ids), 'held prop requires explicit placement/state')
            visible = set(actor_ids + object_ids)
            require(beat.camera.subject_id in visible, 'camera subject not on screen')
            require(set(beat.camera.required_ids) <= visible, 'required camera ID not on screen')
            if beat.retry_camera is not None:
                require(beat.retry_camera.subject_id == beat.camera.subject_id, 'retry camera must frame the same subject')
                require(set(beat.retry_camera.required_ids) <= visible, 'required retry camera ID not on screen')
                require(set(beat.camera.required_ids) <= set(beat.retry_camera.required_ids), 'retry camera cannot drop required framing IDs')
                require(beat.retry_camera != beat.camera, 'retry camera must differ from primary')
            n = len(beat.text.split())
            require(1 <= n <= 29 and not any(c in beat.text for c in '\r\n\x00'), 'beat needs 1–29 spoken words on one line')
            require(beat.text == beat.text.strip(), 'beat text cannot have surrounding whitespace')
            require(all(any(c.isalnum() for c in word) for word in beat.text.split()), 'punctuation-only tokens cannot be word-aligned')
            require(any(c.isalnum() for c in beat.text), 'beat needs speakable text')
            for event in [*beat.actions, *beat.labels, *beat.effects, *beat.prop_moves, *beat.speech]:
                require(0 <= event.word_start <= event.word_end < n, 'event word range outside beat')
            require(beat.actions == sorted(beat.actions, key=lambda a: a.word_start), 'actions must be in word order')
            require(beat.state_changes == sorted(beat.state_changes, key=lambda a: a.word_index), 'state changes must be in word order')
            require(beat.hand_changes == sorted(beat.hand_changes, key=lambda a: a.word_index), 'hand changes must be in word order')
            speech_end = -1
            for speech in sorted(beat.speech, key=lambda s: s.word_start):
                require(speech.cast_id in actor_ids, 'speech actor must be on screen')
                require(speech.word_start > speech_end, 'overlapping speech ranges are not supported by single narrator audio')
                speech_end = speech.word_end
            action_channels = {}
            for action in beat.actions:
                require(action.actor_id in actor_ids, 'action actor not on screen')
                if action.motion != 'pose':
                    require(action.end_position is not None, 'walk/run requires an explicit destination')
                    require(not set(action.joints) & {'left_leg','right_leg','left_knee','right_knee','left_ankle','right_ankle'}, 'gait cannot also author leg rotations')
                else:
                    require(not action.waypoints, 'waypoints require walk/run')
                require((action.reach_hand is None) == (action.reach_point is None), 'reach requires both hand and world point')
                require(sum(x*x for x in action.reach_pole) > 1e-8, 'reach pole cannot be zero')
                channels = set(action.joints)
                if action.reach_hand is not None:
                    arm_channels = {action.reach_hand + '_arm', action.reach_hand + '_elbow'}
                    require(not channels & arm_channels, 'reach IK cannot also author shoulder/elbow rotations in the same event')
                    channels.update(arm_channels)
                if action.end_position is not None:
                    channels.add('position')
                if action.end_facing_degrees is not None or (action.motion != 'pose' and action.follow_heading):
                    channels.add('facing')
                if action.motion != 'pose':
                    channels.update(('left_leg', 'right_leg', 'left_knee', 'right_knee', 'left_ankle', 'right_ankle'))
                for channel in channels:
                    key = (action.actor_id, channel)
                    require(action_channels.get(key, -1) < action.word_start, f'overlapping action channel {key}')
                    action_channels[key] = action.word_end
                require(action.target_id is None or action.target_id in visible, 'action target not on screen')
            label_end = {}
            for label in sorted(beat.labels, key=lambda item: item.word_start):
                require(label.cast_id in actor_ids, 'label actor not on screen')
                require(label_end.get(label.cast_id, -1) < label.word_start, 'overlapping overhead labels on one actor')
                label_end[label.cast_id] = label.word_end
            occupied = {(a.cast_id, side): prop for a in beat.actors
                        for side, prop in [('left', a.left_hand), ('right', a.right_hand)] if prop is not None}
            for change in sorted(beat.hand_changes, key=lambda item: item.word_index):
                require(change.object_id in object_ids, 'handoff object not on screen')
                require(change.word_index < n, 'handoff word outside beat')
                require((change.cast_id is None) == (change.hand is None), 'handoff needs both actor and hand or neither')
                occupied = {hand: prop for hand, prop in occupied.items() if prop != change.object_id}
                if change.cast_id is not None:
                    require(change.cast_id in actor_ids, 'handoff actor not on screen')
                    hand = (change.cast_id, change.hand)
                    require(hand not in occupied, 'handoff destination hand already occupied')
                    occupied[hand] = change.object_id
            move_end = {}
            for move in beat.prop_moves:
                require(move.object_id in object_ids, 'moving prop not on screen')
                require(move_end.get(move.object_id, -1) < move.word_start, 'overlapping prop moves')
                require(not any(change.object_id == move.object_id for change in beat.hand_changes),
                        'prop moves and hand changes must be in separate beats')
                move_end[move.object_id] = move.word_end
            for change in beat.state_changes:
                require(change.object_id in object_ids, 'state change object not on screen')
                require(change.state in props[change.object_id].states, 'unknown target state')
                require(change.word_index < n, 'state change word outside beat')
        return self


class Word(Strict):
    text: Text
    start: Annotated[float, Field(ge=0)]
    end: Annotated[float, Field(gt=0)]

    @model_validator(mode='after')
    def interval(self):
        if self.end <= self.start:
            raise ValueError('word end must follow start')
        return self


class TimedBeat(Strict):
    beat: Beat
    start_frame: int
    end_frame: int
    words: list[Word]

    def event_frames(self, first, last):
        start = min(self.end_frame - 1, max(self.start_frame, ceil(self.words[first].start * FPS)))
        return (start, min(self.end_frame, max(start + 1, ceil(self.words[last].end * FPS))))


def compile_timeline(manifest: CloudManifestV2, words: list[Word], *, audio_seconds: float):
    """Compile contiguous frame intervals from measured, episode-global word times.

    The caller must supply real alignment, not estimated word durations.
    Cuts take place on the first word of the next beat, with at most one frame rounding.
    """
    expected = manifest.script.split()
    if [w.text for w in words] != expected:
        raise ValueError('alignment words must exactly match script tokens')
    if not isfinite(audio_seconds) or audio_seconds <= 0 or words[-1].end > audio_seconds:
        raise ValueError('audio duration does not cover alignment')
    if any(a.end > b.start for a, b in zip(words, words[1:])):
        raise ValueError('overlapping or unordered word timings')
    result = []
    offset = 0
    start = 0
    for beat in manifest.beats:
        count = len(beat.text.split())
        end_index = offset + count
        end = ceil(words[end_index].start * FPS) if end_index < len(words) else ceil(audio_seconds * FPS)
        if end <= start:
            raise ValueError(f'{beat.id}: shot shorter than one frame')
        result.append(TimedBeat(beat=beat, start_frame=start, end_frame=end,
                                words=words[offset:end_index]))
        start, offset = end, end_index
    return result
