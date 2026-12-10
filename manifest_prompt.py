"""Opt-in strict Blender cloud generator prompt; legacy prompts remain available."""
import json
import os
from shot_manifest import CloudManifestV2


def strict_cloud_enabled():
    return os.getenv('SHORTFORGE_CLOUD_SCHEMA', 'legacy') == '2'


DIRECTION = """You are writing and directing Plot Misprint, an original vertical block-avatar animated story.
Open with a visible 'In this town, ...' rule. Immediately show the narrator's name, personal exception,
relationship, and dilemma. Use everyday spoken English, short clear sentences, cause and effect,
a physical clue, a surprising but fair reveal, and a concrete final action. No filler, unexplained moves,
copied stories, unsupported on-screen actions, or repeated plots. Do not rewrite the script in staging.
The renderer does not infer anything from dialogue or descriptions. Supply every piece of visible
geometry and every actor, prop, position, pose, camera and event for EVERY visual idea.

Output exactly one JSON object {"stories": [ ... ]} with each story following the schema below.
Each beat's text is the exact next portion of script (no omitted words, no duplicated words).
Aim for 50–70 short beats for a 120-second story, normally 5–12 words per beat, never over 29 words
or 188 characters. No empty lines. Use lowercase stable IDs, unique within the episode, and six-digit
hex colors. Coordinates are meters, Y up, +X right, avatar front is -Z, facing_degrees rotates around Y.
Actor position is at the feet. Standard avatar is about 2 m tall and 1 m wide with arms.
Hair positions are relative to the head; accessories relative to the actor's feet.
Geometry positions are relative to the owning set or prop root. Each primitive size is XYZ dimensions
(the renderer scales unit meshes). Build a real floor, walls and relevant furniture, not generic backdrops.
All named objects must have visible primitive assemblies and explicit placements/states. Give each prop
distinct colors and scale. A new vault, porch, cat, Mars room, or marked bag is an authored assembly,
not a free-text request to invent an asset. No unsupported asset IDs or external scripts.
For all beats list every visible actor and prop, even background cast. Do not use aliases or implicit names.
Held props must have a placement/state and exactly one hand owner; held offset is relative to the hand.
An action description documents the visual goal; geometry/rotations and positions actually drive animation.
Use initial_joints and joint rotations in degrees for head, torso, shoulders (left_arm/right_arm), elbows, wrists, legs, knees, ankles. Actor local right is +X when facing -Z. Use explicit motion=walk or run, stride and destination for gait; otherwise motion=pose. Keep feet at floor height and don't overlap actors: in every beat keep actor positions, walk waypoints and destinations at least 1.2 m apart (center to center) from every other actor's start AND end position in that beat, and at least 0.6 m plus half the object's size from solid furniture. Body/head scale, eye color, face_details, native hair_style/hair_color and roughness/metallic/emission are explicit appearance controls. Prefer polished native Blender hair_style rather than crude hair boxes; use custom only for authored geometry. Do not use shape=roblox_asset or Roblox catalog IDs for Blender production. Those fields are exclusively for the separately tested Studio preview. For registered static GLB models, shape=asset with exact asset_id and explicit position/rotation/size (size is multiplier of native GLB units). Use only IDs in an approved local asset inventory supplied by the creator, never invent IDs or URLs. Otherwise build explicit primitives. Asset models retain their own materials. No inferred props or locomotion. For walk/run, set solid=true on blocking set primitives or declare precise wall/furniture bounds in collision_boxes (world-space minimum/maximum XYZ; never include the floor). For imported GLB models use collision_boxes; native mesh bounds are not assumed. Add optional walk waypoints to control the route. Grounded gait is level only; allow sufficient spoken words for each stride. The renderer plans around declared obstacles and other actors, never changes the destination, and rejects unresolved crossings. For lip movement, list speech ranges with cast_id and zero-based word_start/word_end only when that visible person is meant to speak; otherwise speech=[] for voiceover. One narrator audio track remains unchanged. Mouth shapes approximate spoken sounds from word timing and voice energy. For reaching, author reach_hand and reach_point (world-space contact point) plus optional reach_pole (torso-local bend direction). Do not also rotate that shoulder or elbow in the same event. For smooth door or prop motion, use prop_moves with exact parent-local position and rotation endpoints; use a separate beat for hand transfers. Avoid overlapping channels.
For a handoff animate both arms toward a shared contact point, then specify hand_changes on the spoken
word; set cast_id and hand to null to place a prop in world space. Provide the position/rotation after transfer.
word_start/word_end/word_index are zero-based indices within that beat (inclusive word ranges).
TTS supplies the measured timestamps; do NOT invent seconds. Avoid overlapping conflicting events.
For state changes provide actual before/after primitive geometry and explicitly carry the new state into
later beats. For labels specify exactly the text, color, person and word range; use [] when no label is visible.
Use camera position, look_at and VERTICAL FOV to clearly show both eyes, faces, the acting hand and relevant object, with space for captions. Medium/close shots still need enough width for the 9:16 crop; do not aim only at the note and cut off the acting face. List additional required_ids (exact actor/prop IDs); use framing=fit with max_fit_fov at least fov_degrees for a bounded, constant whole-shot wider lens when needed, not a zoom. For intentional inserts/POV, use framing=authored and require only what should be visible. Use explicit set light_style (daylight, interior, golden_hour, night, overcast), light_direction_degrees and surface_detail. Build foreground/midground/background using actual named kit objects and authored primitives, not an empty floor or unrelated decorations. Never use a random park to substitute for a porch. Use only stated labels, no character name tags or speculative overhead text.
No camera motion unless end_position or end_look_at is authored. Use null otherwise.
For a keyhole POV use shot_type=pov and mask=keyhole with an explicit scene and camera behind the aperture.
Optionally supply a retry_camera with the same subject to allow one verified reframe; otherwise no automatic
camera change. Do not claim that descriptive text alone creates geometry or lip sync. Explicit walk/run events add gait, not collision-free pathfinding.
Use only the declared keys, valid IDs, explicit lists (including empty lists), and null where allowed.
Return JSON only, preferably as a downloadable JSON file. Validate every reference and narration beat."""
 

def strict_prompt(count=1, seconds=120, theme='', mode='block_story'):
    target = round(seconds * 3.65)
    request = f'Generate {count} original story(s), each about {seconds} seconds and {target} spoken words. Mode: {mode}.'
    if theme.strip():
        request += '\nCreator direction: ' + theme.strip()
    from asset_library import prompt_inventory
    from native_kit import NATIVE_KIT
    request += '\nPrefer detailed native kit geometry for matching objects: shape=kit, kit_id from the exact list below, kit_color, kit_text, explicit position/rotation; size is a multiplier of native dimensions, position is the base anchor. These are Blender-only. Native kit IDs: ' + ', '.join(NATIVE_KIT)
    inventory = json.dumps(prompt_inventory(), ensure_ascii=False, separators=(',', ':'))
    return DIRECTION + '\n\n' + request + '\n\nApproved local asset inventory (use exact IDs only):\n' + inventory + '\n\nJSON Schema for each story:\n' + json.dumps(
        CloudManifestV2.model_json_schema(), ensure_ascii=False, separators=(',', ':'))
