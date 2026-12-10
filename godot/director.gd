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

func v(a: Array) -> Vector3:
	return Vector3(float(a[0]), float(a[1]), float(a[2]))

func node_at(parent: Node3D, where: Vector3) -> Node3D:
	var n := Node3D.new()
	parent.add_child(n)
	n.position = where
	return n

func piece(parent: Node3D, spec: Dictionary) -> void:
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
			shape.radius = 0.25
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
	material.roughness = 0.8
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
	block(root, Vector3(0,1.03,0), Vector3(.74,.68,.42), appearance.shirt)
	var head := node_at(root, Vector3(0,1.70,0))
	joints["head"] = head
	block(head, Vector3.ZERO, Vector3(.62,.58,.56), appearance.skin)
	# Local forward is -Z.
	for x in [-.15,.15]:
		block(head, Vector3(x,.07,-.285), Vector3(.065,.09,.018), "#262222")
	var mouth_width := .19
	var mouth_height := .035
	var mood: String = a.expression
	if mood in ["surprised","scared"]:
		mouth_width = .09
		mouth_height = .11
	block(head, Vector3(0,-.13,-.285), Vector3(mouth_width,mouth_height,.018), "#583832")
	if mood in ["happy","smirk"]:
		block(head, Vector3(-.105,-.10,-.286),Vector3(.04,.08,.018),"#583832")
		block(head, Vector3(.105,-.10,-.286),Vector3(.04,.08,.018),"#583832")
	if mood in ["sad","worried","angry","determined"]:
		for side in [-1.0,1.0]:
			var brow := node_at(head,Vector3(side*.15,.18,-.29))
			brow.rotation_degrees.z = side * (18.0 if mood in ["angry","determined"] else -18.0)
			block(brow,Vector3.ZERO,Vector3(.12,.03,.02),"#382b25")
	for p in appearance.hair:
		piece(head, p)
	for p in appearance.accessories:
		piece(root, p)
	var hands := {}
	for side in ["left","right"]:
		var sign_value := -1.0 if side == "left" else 1.0
		var arm := node_at(root, Vector3(sign_value*.50,1.34,0))
		joints[side+"_arm"] = arm
		block(arm, Vector3(0,-.20,0), Vector3(.25,.40,.28), appearance.shirt)
		block(arm, Vector3(0,-.48,0), Vector3(.24,.19,.26), appearance.skin)
		hands[side] = node_at(arm, Vector3(0,-.55,-.16))
		var leg := node_at(root, Vector3(sign_value*.19,.69,0))
		joints[side+"_leg"] = leg
		block(leg, Vector3(0,-.26,0), Vector3(.33,.53,.34), appearance.pants)
		block(leg, Vector3(0,-.61,-.055), Vector3(.34,.16,.45), appearance.shoes)
	actors[a.cast_id] = {"root":root,"joints":joints,"hands":hands,"spec":a}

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
	env.ambient_light_energy = 0.75
	environment.environment = env
	stage.add_child(environment)
	var sun := DirectionalLight3D.new()
	stage.add_child(sun)
	sun.rotation_degrees = Vector3(-52,-35,0)
	sun.light_color = Color(set_spec.lighting)
	sun.light_energy = 1.1
	sun.shadow_enabled = true
	for p in set_spec.pieces:
		piece(stage,p)
	for a in beat.actors:
		build_actor(a,lookup(data.cast,a.cast_id))
	for p in set_spec.objects + beat.objects:
		var root := node_at(stage,v(p.position))
		root.rotation_degrees = v(p.rotation_degrees)
		props[p.object_id] = {"root":root}
		set_prop_state(p.object_id,p.state)
	for a in beat.actors:
		for side in ["left","right"]:
			var id = a[side+"_hand"]
			if id != null:
				var prop_root: Node3D = props[id].root
				prop_root.reparent(actors[a.cast_id].hands[side],false)
				prop_root.position = Vector3.ZERO
	for spec in beat.labels:
		var label := Label3D.new()
		actors[spec.cast_id].root.add_child(label)
		label.position = Vector3(0,2.22,0)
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
	return ceili(float(timed.words[index].start)*30.0)

func end_word(index: int) -> int:
	return ceili(float(timed.words[index].end)*30.0)

func active(spec: Dictionary) -> bool:
	return frame >= start_word(int(spec.word_start)) and frame < end_word(int(spec.word_end))

func draw_frame() -> void:
	while current+1 < timeline.size() and frame >= int(timeline[current+1].start_frame):
		current += 1
		load_shot(current)
	if current < 0:
		return
	for actor in actors.values():
		actor.root.position = v(actor.spec.position)
		actor.root.rotation_degrees.y = float(actor.spec.facing_degrees)
		for joint in actor.joints.values():
			joint.rotation_degrees = Vector3.ZERO
	for event in beat.actions:
		var start := start_word(int(event.word_start))
		var end := maxi(start+1,end_word(int(event.word_end)))
		var t := smoothstep(0.0,1.0,clampf(float(frame-start)/float(end-start),0.0,1.0))
		if frame < start:
			continue
		var actor: Dictionary = actors[event.actor_id]
		var root: Node3D = actor.root
		if event.end_position != null:
			root.position = root.position.lerp(v(event.end_position),t)
		if event.end_facing_degrees != null:
			root.rotation_degrees.y = lerp_angle(root.rotation.y,deg_to_rad(float(event.end_facing_degrees)),t)*180.0/PI
		for joint in event.joints:
			actor.joints[joint].rotation_degrees = actor.joints[joint].rotation_degrees.lerp(v(event.joints[joint]),t)
	for change in beat.state_changes:
		if frame == start_word(int(change.word_index)):
			set_prop_state(change.object_id,change.state)
	for change in beat.hand_changes:
		if frame == start_word(int(change.word_index)):
			var root: Node3D = props[change.object_id].root
			var parent: Node3D = stage
			if change.cast_id != null:
				parent = actors[change.cast_id].hands[change.hand]
			if root.get_parent() != parent:
				root.reparent(parent,false)
			root.position = v(change.position)
			root.rotation_degrees = v(change.rotation_degrees)
	for item in labels:
		item.node.visible = active(item.spec)
	for item in effects:
		item.node.visible = active(item.spec)
	var t := clampf(float(frame-int(timed.start_frame))/maxf(1.0,float(timed.end_frame-timed.start_frame-1)),0.0,1.0)
	var spec: Dictionary = beat.camera
	camera.position = v(spec.position) if spec.end_position == null else v(spec.position).lerp(v(spec.end_position),t)
	var target := v(spec.look_at) if spec.end_look_at == null else v(spec.look_at).lerp(v(spec.end_look_at),t)
	camera.look_at(target,Vector3.UP)

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 1 or not FileAccess.file_exists(args[0]):
		push_error("Provide a compiled timeline path after --")
		get_tree().quit(1)
		set_process(false)
		return
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	if not parsed is Dictionary:
		push_error("Invalid timeline JSON")
		get_tree().quit(1)
		set_process(false)
		return
	data = parsed.manifest
	timeline = parsed.timeline

func _process(_delta: float) -> void:
	if frame >= int(timeline[-1].end_frame):
		return
	draw_frame()
	frame += 1
