extends Node3D
# Manifest-only preview. Every visible object is explicitly authored.
var data: Dictionary
var timeline: Array
var current := -1
var overlay: ColorRect
var frame := 0
var stage: Node3D
var camera: Camera3D
var actors := {}
var props := {}
var labels: Array = []
var effects: Array = []
var beat: Dictionary
var timed: Dictionary
var issues := {}
var payload_path: String
var asset_paths: Dictionary = {}
var asset_scenes: Dictionary = {}

func v(a: Array) -> Vector3:
	return Vector3(float(a[0]), float(a[1]), float(a[2]))

func node_at(parent: Node3D, where: Vector3) -> Node3D:
	var n := Node3D.new()
	parent.add_child(n)
	n.position = where
	return n

func asset_piece(parent: Node3D, spec: Dictionary) -> void:
	var id: String = spec.asset_id
	if not asset_paths.has(id):
		push_error("Unresolved registered asset: "+id)
		get_tree().quit(1)
		return
	if not asset_scenes.has(id):
		var document := GLTFDocument.new()
		var state := GLTFState.new()
		var error := document.append_from_file(str(asset_paths[id].path),state)
		if error != OK:
			push_error("GLB import failed: "+id+" / "+str(error))
			get_tree().quit(1)
			return
		var scene := document.generate_scene(state)
		if not is_instance_valid(scene):
			push_error("Empty GLB scene: "+id)
			get_tree().quit(1)
			return
		asset_scenes[id] = scene
	var pivot := node_at(parent,v(spec.position))
	pivot.rotation_degrees = v(spec.rotation_degrees)
	pivot.scale = v(spec.size)
	var instance: Node = asset_scenes[id].duplicate()
	pivot.add_child(instance)

func piece(parent: Node3D, spec: Dictionary) -> void:
	if spec.shape == "asset":
		asset_piece(parent,spec)
		return
	var m := MeshInstance3D.new()
	var shape
	match spec.shape:
		"box":
			shape = BoxMesh.new()
		"sphere":
			shape = SphereMesh.new()
			shape.radius = 0.5
			shape.height = 1.0
		"cylinder", "cone":
			shape = CylinderMesh.new()
			shape.top_radius = 0.0 if spec.shape == "cone" else 0.5
			shape.bottom_radius = 0.5
			shape.height = 1.0
		"capsule":
			shape = CapsuleMesh.new()
			shape.radius = 0.5
			shape.height = 1.0
		"torus":
			shape = TorusMesh.new()
			shape.inner_radius = 0.25
			shape.outer_radius = 0.5
		_:
			push_error("Unsupported shape: " + str(spec.shape))
			get_tree().quit(1)
			return
	var material := StandardMaterial3D.new()
	material.albedo_color = Color(spec.color)
	material.roughness = float(spec.get("roughness",0.65))
	material.metallic = float(spec.get("metallic",0.0))
	if float(spec.get("emission",0.0)) > 0.0:
		material.emission_enabled = true
		material.emission = Color(spec.color)
		material.emission_energy_multiplier = float(spec.emission)
	m.mesh = shape
	m.material_override = material
	parent.add_child(m)
	m.position = v(spec.position)
	m.rotation_degrees = v(spec.rotation_degrees)
	m.scale = v(spec.size)

func block(parent: Node3D, where: Vector3, size: Vector3, color: String) -> void:
	piece(parent, {"shape":"box", "position":[where.x,where.y,where.z],
		"size":[size.x,size.y,size.z], "rotation_degrees":[0,0,0], "color":color})

func build_actor(a: Dictionary, appearance: Dictionary) -> void:
	var root := node_at(stage, v(a.position))
	root.rotation_degrees.y = float(a.facing_degrees)
	var joints := {}
	root.scale = Vector3.ONE * float(appearance.get("body_scale",1.0))
	var torso := node_at(root,Vector3(0,0.78,0))
	joints["torso"] = torso
	block(root,Vector3(0,.67,0),Vector3(.63,.24,.40),appearance.pants)
	block(torso, Vector3(0,.29,0), Vector3(.74,.58,.42), appearance.shirt)
	block(torso,Vector3(0,.60,0),Vector3(.22,.12,.22),appearance.skin)
	var head := node_at(torso, Vector3(0,.92,0))
	head.scale = Vector3.ONE * float(appearance.get("head_scale",1.0))
	joints["head"] = head
	block(head, Vector3.ZERO, Vector3(.62,.58,.56), appearance.skin)
	# Local forward is -Z.
	for x in [-.15,.15]:
		block(head, Vector3(x,.07,-.285), Vector3(.10,.115,.018), "#f9f6ef")
		block(head, Vector3(x,.07,-.300), Vector3(.060,.085,.018),appearance.get("eye_color","#29232b"))
		block(head, Vector3(x+.014,.094,-.312), Vector3(.020,.022,.012),"#ffffff")
	var mouth_width := .19
	var mouth_height := .035
	var mood: String = a.expression
	if mood in ["surprised","scared"]:
		mouth_width = .09
		mouth_height = .11
	var mouth := node_at(head,Vector3(0,-.13,-.287))
	block(mouth,Vector3.ZERO,Vector3.ONE,"#583832")
	mouth.scale = Vector3(mouth_width,mouth_height,.018)
	var teeth := node_at(head,Vector3(0,-.115,-.299))
	block(teeth,Vector3.ZERO,Vector3.ONE,"#fff8e8")
	teeth.scale = Vector3(.11,.015,.012)
	teeth.visible = false
	if mood in ["happy","smirk"]:
		block(head, Vector3(-.105,-.10,-.286),Vector3(.04,.08,.018),"#583832")
		block(head, Vector3(.105,-.10,-.286),Vector3(.04,.08,.018),"#583832")
	if mood in ["sad","worried","angry","determined"]:
		for side in [-1.0,1.0]:
			var brow := node_at(head,Vector3(side*.15,.18,-.29))
			brow.rotation_degrees.z = side * (18.0 if mood in ["angry","determined"] else -18.0)
			block(brow,Vector3.ZERO,Vector3(.12,.03,.02),"#382b25")
	for p in appearance.get("face_details",[]):
		piece(head,p)
	for p in appearance.hair:
		piece(head, p)
	for p in appearance.accessories:
		piece(root, p)
	var hands := {}
	for side in ["left","right"]:
		# Actor's local right is +X when facing -Z.
		var sign_value := -1.0 if side == "left" else 1.0
		var arm := node_at(torso, Vector3(sign_value*.50,.53,0))
		joints[side+"_arm"] = arm
		block(arm, Vector3(0,-.16,0), Vector3(.25,.32,.28), appearance.shirt)
		var elbow := node_at(arm, Vector3(0,-.32,0))
		joints[side+"_elbow"] = elbow
		block(elbow,Vector3(0,-.11,0),Vector3(.23,.22,.24),appearance.skin)
		var wrist := node_at(elbow,Vector3(0,-.23,0))
		joints[side+"_wrist"] = wrist
		block(wrist,Vector3(0,-.065,0),Vector3(.24,.13,.26),appearance.skin)
		hands[side] = node_at(wrist, Vector3(0,-.09,0))
		var leg := node_at(root, Vector3(sign_value*.18,.63,0))
		joints[side+"_leg"] = leg
		block(leg,Vector3(0,-.145,0),Vector3(.32,.29,.34),appearance.pants)
		var knee := node_at(leg,Vector3(0,-.29,0))
		joints[side+"_knee"] = knee
		block(knee,Vector3(0,-.12,0),Vector3(.31,.24,.32),appearance.pants)
		var ankle := node_at(knee,Vector3(0,-.24,0))
		joints[side+"_ankle"] = ankle
		block(ankle,Vector3(0,-.05,-.065),Vector3(.34,.10,.45),appearance.shoes)
	actors[a.cast_id] = {"root":root,"joints":joints,"hands":hands,"spec":a,
		"mouth":mouth,"teeth":teeth,"rest_mouth":mouth.scale}

func lookup(items: Array, id: String) -> Dictionary:
	for item in items:
		if item.id == id:
			return item
	push_error("Missing ID: " + id)
	get_tree().quit(1)
	return {}

func set_prop_state(id: String, state: String) -> void:
	var entry: Dictionary = props[id]
	if entry.get("state","") == state:
		return
	var root: Node3D = entry.root
	for child in root.get_children():
		root.remove_child(child)
		child.queue_free()
	for p in lookup(data.props,id).states[state]:
		piece(root,p)
	entry.state = state
	props[id] = entry

func load_shot(i: int) -> void:
	if is_instance_valid(stage):
		remove_child(stage)
		stage.queue_free()
	stage = Node3D.new()
	add_child(stage)
	actors.clear()
	props.clear()
	labels.clear()
	effects.clear()
	timed = timeline[i]
	beat = timed.beat
	var set_spec := lookup(data.sets,beat.set_id)
	var environment := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(set_spec.background)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(set_spec.lighting)
	env.ambient_light_energy = 0.55
	environment.environment = env
	stage.add_child(environment)
	var sun := DirectionalLight3D.new()
	stage.add_child(sun)
	sun.rotation_degrees = Vector3(-52,-35,0)
	sun.light_color = Color(set_spec.lighting)
	sun.light_energy = 1.3
	sun.shadow_enabled = true
	var fill := DirectionalLight3D.new()
	stage.add_child(fill)
	fill.rotation_degrees = Vector3(-25,135,0)
	fill.light_color = Color("#dce9ff")
	fill.light_energy = .35
	for p in set_spec.pieces:
		piece(stage,p)
	for a in beat.actors:
		build_actor(a,lookup(data.cast,a.cast_id))
	for p in set_spec.objects + beat.objects:
		var root := node_at(stage,v(p.position))
		root.rotation_degrees = v(p.rotation_degrees)
		props[p.object_id] = {"root":root,"spec":p}
		set_prop_state(p.object_id,p.state)
	for a in beat.actors:
		for side in ["left","right"]:
			var id = a[side+"_hand"]
			if id != null:
				var prop_root: Node3D = props[id].root
				# Placement coordinates are hand-local when initially held.
				prop_root.reparent(actors[a.cast_id].hands[side],false)
	for spec in beat.labels:
		var label := Label3D.new()
		actors[spec.cast_id].root.add_child(label)
		label.position = Vector3(0,2.08+0.32*float(lookup(data.cast,spec.cast_id).get("head_scale",1.0)),0)
		label.text = spec.text
		label.modulate = Color(spec.color)
		label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		label.font_size = 72
		label.pixel_size = .005
		label.outline_size = 10
		labels.append({"node":label,"spec":spec})
	for spec in beat.effects:
		var root := node_at(stage,Vector3.ZERO)
		for p in spec.pieces:
			piece(root,p)
		effects.append({"node":root,"spec":spec})
	camera = Camera3D.new()
	stage.add_child(camera)
	camera.fov = float(beat.camera.fov_degrees)
	camera.current = true
	var canvas := CanvasLayer.new()
	stage.add_child(canvas)
	overlay = ColorRect.new()
	canvas.add_child(overlay)
	overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var shader := Shader.new()
	shader.code = """shader_type canvas_item;
void fragment() {
	vec2 p = UV - vec2(0.5,0.40);
	p.x *= 0.5625;
	float circle = length(p) - 0.145;
	float stem = max(abs(p.x)-0.048, max(-p.y, p.y-0.35));
	float hole = min(circle, stem);
	COLOR = vec4(0.015,0.012,0.01,smoothstep(-0.005,0.004,hole));
}"""
	var shader_material := ShaderMaterial.new()
	shader_material.shader = shader
	overlay.material = shader_material
	overlay.visible = beat.camera.mask == "keyhole"

func start_word(index: int) -> int:
	return clampi(ceili(float(timed.words[index].start)*30.0),int(timed.start_frame),int(timed.end_frame)-1)

func end_word(index: int) -> int:
	return clampi(ceili(float(timed.words[index].end)*30.0),start_word(index)+1,int(timed.end_frame))

func active(spec: Dictionary) -> bool:
	return frame >= start_word(int(spec.word_start)) and frame < end_word(int(spec.word_end))

func note_issue(code: String, detail: String) -> void:
	var key := str(beat.id)+":"+code+":"+detail
	if not issues.has(key):
		issues[key] = {"beat":beat.id,"code":code,"detail":detail,"first_frame":frame,"frames":0}
	issues[key].frames += 1

func event_progress(first: int, last: int) -> float:
	var start := start_word(first)
	var end := end_word(last)
	return smoothstep(0.0,1.0,clampf(float(frame-start)/float(maxi(1,end-start-1)),0.0,1.0)) if end-start > 1 else 1.0

# Solve a two-link limb in its parent coordinates. Keep the bend direction stable.
func solve_limb(first: Node3D, second: Node3D, world_target: Vector3, pole: Vector3,
		upper_length: float, lower_length: float, weight: float) -> float:
	var parent: Node3D = first.get_parent()
	var target := parent.to_local(world_target)-first.position
	var distance := target.length()
	if distance < .0001:
		return distance
	var direction := target/distance
	var d := clampf(distance,absf(upper_length-lower_length)+.002,upper_length+lower_length-.001)
	var bend := pole-direction*pole.dot(direction)
	if bend.length_squared() < .0001:
		bend = Vector3.RIGHT-direction*direction.x
	if bend.length_squared() < .0001:
		bend = Vector3.FORWARD-direction*direction.z
	bend = bend.normalized()
	var along := (upper_length*upper_length-lower_length*lower_length+d*d)/(2.0*d)
	var height := sqrt(maxf(0.0,upper_length*upper_length-along*along))
	var elbow_point := direction*along+bend*height
	var q1 := Quaternion(Vector3.DOWN,elbow_point.normalized())
	var q2 := Quaternion(Vector3.DOWN,q1.inverse()*(direction*d-elbow_point).normalized())
	first.quaternion = first.quaternion.slerp(q1,weight)
	second.quaternion = second.quaternion.slerp(q2,weight)
	return absf(distance-d)

func ground_feet(actor: Dictionary, pose: Dictionary, actor_id: String) -> void:
	var root: Node3D = actor.root
	# A small pelvis drop allows planted feet to reach forward/back without stretching.
	var drop := 0.0
	for side in ["left","right"]:
		var target := root.to_local(v(pose[side+"_foot"]))
		var hip: Node3D = actor.joints[side+"_leg"]
		var dx := target.x-hip.position.x
		var dz := target.z-hip.position.z
		var vertical := hip.position.y-target.y
		var max_vertical := sqrt(maxf(.05,.529*.529-dx*dx-dz*dz))
		drop = maxf(drop,vertical-max_vertical)
	root.position.y -= clampf(drop,0.0,.13)*root.scale.y
	for side in ["left","right"]:
		var hip: Node3D = actor.joints[side+"_leg"]
		var knee: Node3D = actor.joints[side+"_knee"]
		var ankle: Node3D = actor.joints[side+"_ankle"]
		var point := v(pose[side+"_foot"])
		var error := solve_limb(hip,knee,point,Vector3.FORWARD,.29,.24,1.0)
		# Keep the sole level; rotation is relative to the actor facing.
		ankle.quaternion = (hip.quaternion*knee.quaternion).inverse()
		if error > .035:
			note_issue("foot_ik_unreachable",actor_id+":"+side)
		if ankle.global_position.distance_to(point) > .05:
			note_issue("foot_contact_error",actor_id+":"+side)

func animate_mouth() -> void:
	var local_frame := frame-int(timed.start_frame)
	var cues: Dictionary = timed.get("mouth_frames",{})
	for id in actors:
		var actor: Dictionary = actors[id]
		var mouth: Node3D = actor.mouth
		var teeth: Node3D = actor.teeth
		mouth.scale = actor.rest_mouth
		teeth.visible = false
		if not cues.has(id):
			continue
		var values: Array = cues[id]
		if local_frame < 0 or local_frame >= values.size():
			continue
		var cue: Array = values[local_frame]
		if float(cue[2]) > 0.0:
			mouth.scale = Vector3(float(cue[0]),float(cue[1]),.018)
			teeth.visible = float(cue[1]) > .065 and float(cue[0]) > .13
			teeth.position.y = -.13+float(cue[1])*.24
			teeth.scale.x = float(cue[0])*.62

func reach_arm(actor: Dictionary, event: Dictionary, weight: float) -> void:
	var side: String = event.reach_hand
	var shoulder: Node3D = actor.joints[side+"_arm"]
	var elbow: Node3D = actor.joints[side+"_elbow"]
	var error := solve_limb(shoulder,elbow,v(event.reach_point),
		v(event.get("reach_pole",[0,-1,0])),.32,.32,weight)
	if weight > .98 and error > .035:
		note_issue("unreachable_hand_target",str(event.actor_id)+":"+side)
	var hand: Node3D = actor.hands[side]
	if weight > .98 and hand.global_position.distance_to(v(event.reach_point)) > .05:
		note_issue("hand_contact_error",str(event.actor_id)+":"+side)

func check_composition() -> void:
	# Cheap geometric diagnostics, not mesh collision or visibility proof.
	var subject: String = beat.camera.subject_id
	var target: Vector3
	if actors.has(subject):
		var root: Node3D = actors[subject].root
		target = root.to_global(Vector3(0,1.15,0))
	else:
		target = props[subject].root.global_position
	var viewport_size := get_viewport().get_visible_rect().size
	var screen := camera.unproject_position(target)
	if camera.is_position_behind(target) or screen.x < 0 or screen.y < 0 or screen.x > viewport_size.x or screen.y > viewport_size.y:
		note_issue("subject_outside_frame",subject)
	var ids := actors.keys()
	for i in range(ids.size()):
		for j in range(i+1,ids.size()):
			var a: Node3D = actors[ids[i]].root
			var b: Node3D = actors[ids[j]].root
			var separation := a.global_position-b.global_position
			if absf(separation.y) < 1.0 and Vector2(separation.x,separation.z).length() < .35*(a.scale.x+b.scale.x):
				note_issue("possible_actor_overlap",str(ids[i])+":"+str(ids[j]))

func draw_frame() -> void:
	while current+1 < timeline.size() and frame >= int(timeline[current+1].start_frame):
		current += 1
		load_shot(current)
	if current < 0:
		return
	for actor in actors.values():
		actor.root.position = v(actor.spec.position)
		actor.root.rotation_degrees.y = float(actor.spec.facing_degrees)
		for key in actor.joints:
			actor.joints[key].rotation_degrees = v(actor.spec.get("initial_joints",{}).get(key,[0,0,0]))
	var motion_frames: Dictionary = timed.get("motion_frames",{})
	for event_index in range(beat.actions.size()):
		var event: Dictionary = beat.actions[event_index]
		var start := start_word(int(event.word_start))
		var end := maxi(start+1,end_word(int(event.word_end)))
		var t := event_progress(int(event.word_start),int(event.word_end))
		if frame < start:
			continue
		var actor: Dictionary = actors[event.actor_id]
		var root: Node3D = actor.root
		var motion: String = event.get("motion","pose")
		var plan_key := str(event_index)
		if motion_frames.has(plan_key):
			var plan: Dictionary = motion_frames[plan_key]
			var poses: Array = plan.frames
			var pose: Dictionary = poses[clampi(frame-int(plan.start),0,poses.size()-1)]
			root.position = v(pose.position)
			root.rotation_degrees.y = float(pose.yaw)
			if frame < end:
				ground_feet(actor,pose,str(event.actor_id))
				# Optional free arm counter-swing. Authored arm rotations and held props take precedence.
				var swing := sin(float(frame-start)*.24)*14.0*sin(PI*t)
				for side in ["left","right"]:
					if actor.spec[side+"_hand"] == null and event.get("reach_hand") != side and not event.joints.has(side+"_arm"):
						actor.joints[side+"_arm"].rotation_degrees.x = swing*(1.0 if side=="left" else -1.0)
		else:
			if event.end_position != null:
				root.position = root.position.lerp(v(event.end_position),t)
			if event.end_facing_degrees != null:
				root.rotation_degrees.y = lerp_angle(root.rotation.y,deg_to_rad(float(event.end_facing_degrees)),t)*180.0/PI
		for joint in event.joints:
			actor.joints[joint].rotation_degrees = actor.joints[joint].rotation_degrees.lerp(v(event.joints[joint]),t)
		if event.get("reach_hand") != null:
			reach_arm(actor,event,t)
	# Moves use parent-local coordinates and explicit endpoints, with no guessed geometry.
	for entry in props.values():
		var prop: Node3D = entry.root
		var has_transfer := false
		for change in beat.hand_changes:
			if change.object_id == entry.spec.object_id and frame >= start_word(int(change.word_index)):
				has_transfer = true
		if not has_transfer:
			prop.position = v(entry.spec.position)
			prop.rotation_degrees = v(entry.spec.rotation_degrees)
	for move in beat.get("prop_moves",[]):
		if frame >= start_word(int(move.word_start)):
			var prop: Node3D = props[move.object_id].root
			var weight := event_progress(int(move.word_start),int(move.word_end))
			prop.position = prop.position.lerp(v(move.end_position),weight)
			prop.rotation_degrees = prop.rotation_degrees.lerp(v(move.end_rotation_degrees),weight)
	for change in beat.state_changes:
		if frame == start_word(int(change.word_index)):
			set_prop_state(change.object_id,change.state)
	for change in beat.hand_changes:
		if frame == start_word(int(change.word_index)):
			var root: Node3D = props[change.object_id].root
			var previous := root.global_position
			var parent: Node3D = stage
			if change.cast_id != null:
				parent = actors[change.cast_id].hands[change.hand]
			if root.get_parent() != parent:
				root.reparent(parent,false)
			root.position = v(change.position)
			root.rotation_degrees = v(change.rotation_degrees)
			if previous.distance_to(root.global_position) > .18:
				note_issue("handoff_jump",str(change.object_id))
	for item in labels:
		item.node.visible = active(item.spec)
	for item in effects:
		item.node.visible = active(item.spec)
	var t := clampf(float(frame-int(timed.start_frame))/maxf(1.0,float(timed.end_frame-timed.start_frame-1)),0.0,1.0)
	var spec: Dictionary = beat.camera
	camera.position = v(spec.position) if spec.end_position == null else v(spec.position).lerp(v(spec.end_position),t)
	var target := v(spec.look_at) if spec.end_look_at == null else v(spec.look_at).lerp(v(spec.end_look_at),t)
	var direction := (target-camera.position).normalized()
	var up := Vector3.FORWARD if absf(direction.dot(Vector3.UP)) > .999 else Vector3.UP
	camera.look_at(target,up)
	animate_mouth()
	check_composition()

func _exit_tree() -> void:
	for scene in asset_scenes.values():
		if is_instance_valid(scene):
			scene.free()
	asset_scenes.clear()

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 1 or not FileAccess.file_exists(args[0]):
		push_error("Provide a compiled timeline path after --")
		get_tree().quit(1)
		set_process(false)
		return
	payload_path = args[0]
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(payload_path))
	if not parsed is Dictionary:
		push_error("Invalid timeline JSON")
		get_tree().quit(1)
		set_process(false)
		return
	data = parsed.manifest
	timeline = parsed.timeline
	asset_paths = parsed.get("assets",{})

func _process(_delta: float) -> void:
	if frame >= int(timeline[-1].end_frame):
		return
	draw_frame()
	frame += 1
	if frame == int(timeline[-1].end_frame):
		var report := FileAccess.open(payload_path.get_base_dir().path_join("godot-diagnostics.json"),FileAccess.WRITE)
		if report:
			report.store_string(JSON.stringify({"frames":frame,"issues":issues.values()},"  "))
