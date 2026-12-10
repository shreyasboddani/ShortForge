-- Install as a local Studio plugin. Never publishes, signs in, imports arbitrary scripts or edits existing places.
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local Lighting = game:GetService("Lighting")
local ServerStorage = game:GetService("ServerStorage")
local toolbar = plugin:CreateToolbar("ShortForge")
local open = toolbar:CreateButton("Preview", "Open disposable ShortForge cinematic preview", "")
local widget = plugin:CreateDockWidgetPluginGui("ShortForgePreview", DockWidgetPluginGuiInfo.new(
	Enum.InitialDockState.Right, false, false, 340, 395, 280, 350))
widget.Title = "ShortForge R15 Preview"
local layout = Instance.new("UIListLayout", widget)
layout.Padding = UDim.new(0, 7)
local function field(class, value, height)
	local n = Instance.new(class)
	n.Size = UDim2.new(1, -12, 0, height)
	n.Text = value
	n.Parent = widget
	return n
end
local url = field("TextBox", "http://127.0.0.1:8765/preview", 32)
url.ClearTextOnFocus = false
local token = field("TextBox", "", 32)
token.PlaceholderText = "Paste one-session token"
token.ClearTextOnFocus = false
local play = field("TextButton", "Load and play preview", 36)
local stop = field("TextButton", "Stop / clean preview", 32)
local shotIndex=field("TextBox", "1", 26)
shotIndex.PlaceholderText="Shot number (one-based)"
shotIndex.ClearTextOnFocus=false
local frameIndex=field("TextBox", "0", 26)
frameIndex.PlaceholderText="Frame in shot (zero-based)"
frameIndex.ClearTextOnFocus=false
local inspect=field("TextButton", "Inspect exact shot/frame", 32)
local status = field("TextLabel", "Use a new, empty, unsaved local place.", 90)
status.TextWrapped = true
open.Click:Connect(function() widget.Enabled = not widget.Enabled end)

local stage = nil
local running = false
local cameraBefore = nil
local cameraTypeBefore = nil
local fovBefore = nil
local avatarTemplates = {}
local hiddenTemplate={}
local lightBefore = nil
local generation = 0
local STUDS = 3

local function vec(v) return Vector3.new(v[1],v[2],v[3])*STUDS end
local function angle(v) return CFrame.fromEulerAnglesXYZ(math.rad(v[1]),math.rad(v[2]),math.rad(v[3])) end
local function cf(pos,rot) return CFrame.new(vec(pos))*angle(rot) end
local function rgb(s) return Color3.fromRGB(tonumber(s:sub(2,3),16),tonumber(s:sub(4,5),16),tonumber(s:sub(6,7),16)) end
local function mix(a,b,t) return {a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t,a[3]+(b[3]-a[3])*t} end
local function ease(t) t=math.clamp(t,0,1);return t*t*(3-2*t) end

local function hideTemplate()
	-- Only default root template objects in the disposable local place, never arbitrary scenery.
	for _,obj in ipairs(workspace:GetChildren()) do
		if (obj.Name=="Baseplate" and obj:IsA("BasePart")) or (obj.Name=="SpawnLocation" and obj:IsA("SpawnLocation")) then
			for _,part in ipairs({obj,table.unpack(obj:GetDescendants())}) do
				if part:IsA("BasePart") or part:IsA("Decal") or part:IsA("Texture") then
					hiddenTemplate[part]=part.Transparency;part.Transparency=1
				end
			end
		end
	end
end

local function clean()
	generation += 1
	running = false
	if stage then stage:Destroy(); stage=nil end
	local cam=workspace.CurrentCamera
	if cam and cameraBefore then cam.CFrame=cameraBefore;cam.CameraType=cameraTypeBefore;cam.FieldOfView=fovBefore end
	cameraBefore=nil
	for obj,value in pairs(hiddenTemplate) do if obj.Parent then obj.Transparency=value end end
	hiddenTemplate={}
	for _,model in pairs(avatarTemplates) do model:Destroy() end
	avatarTemplates={}
	if lightBefore then
		Lighting.Ambient=lightBefore[1]; Lighting.OutdoorAmbient=lightBefore[2]; Lighting.Brightness=lightBefore[3]; Lighting.ClockTime=lightBefore[4]
		lightBefore=nil
	end
	status.Text="Stopped; preview objects removed."
end
stop.MouseButton1Click:Connect(clean)
plugin.Unloading:Connect(clean)

local function byId(list)
	local out={}
	for _,item in ipairs(list) do out[item.id]=item end
	return out
end

local function makePiece(spec,parent,origin)
	local localCF=origin*cf(spec.position,spec.rotation_degrees)
	if spec.shape=="roblox_asset" then
		local approved=ServerStorage:FindFirstChild("ShortForgeApprovedAssets")
		local template=approved and approved:FindFirstChild(spec.roblox_asset_id)
		assert(template and template:IsA("Model"),"Missing approved Studio model: "..tostring(spec.roblox_asset_id))
		local model=template:Clone()
		for _,d in ipairs(model:GetDescendants()) do
			if d:IsA("LuaSourceContainer") or d:IsA("Sound") or d:IsA("RemoteEvent") or d:IsA("RemoteFunction") then d:Destroy()
			elseif d:IsA("BasePart") then d.Anchored=true;d.CanCollide=false;d.CanTouch=false;d.CanQuery=false end
		end
		assert(math.abs(spec.size[1]-spec.size[2])<.001 and math.abs(spec.size[2]-spec.size[3])<.001,"Studio template scale must be uniform")
		model:ScaleTo(model:GetScale()*spec.size[1]);model:PivotTo(localCF);model.Parent=parent
		return model
	end
	local p=Instance.new("Part")
	p.Name="Authored "..spec.shape
	p.Anchored=true;p.CanCollide=false;p.CanTouch=false;p.CanQuery=false
	p.Color=rgb(spec.color);p.Material=spec.emission>0 and Enum.Material.Neon or Enum.Material.SmoothPlastic
	p.Size=vec(spec.size);p.CFrame=localCF
	if spec.shape=="sphere" then p.Shape=Enum.PartType.Ball
	elseif spec.shape=="cylinder" then
		p.Shape=Enum.PartType.Cylinder
		p.Size=Vector3.new(spec.size[2],spec.size[1],spec.size[3])*STUDS
		p.CFrame=localCF*CFrame.Angles(0,0,math.pi/2)
	else assert(spec.shape=="box","Unsupported Studio geometry "..spec.shape) end
	p.Parent=parent
	return p
end

local JOINTS={head="Neck",torso="Waist",left_arm="LeftShoulder",right_arm="RightShoulder",
	left_elbow="LeftElbow",right_elbow="RightElbow",left_wrist="LeftWrist",right_wrist="RightWrist",
	left_leg="LeftHip",right_leg="RightHip",left_knee="LeftKnee",right_knee="RightKnee",left_ankle="LeftAnkle",right_ankle="RightAnkle"}

local function prepareAvatar(a)
	local desc=Instance.new("HumanoidDescription")
	local skin=rgb(a.skin)
	desc.HeadColor=skin;desc.LeftArmColor=skin;desc.RightArmColor=skin
	desc.TorsoColor=rgb(a.shirt);desc.LeftLegColor=rgb(a.pants);desc.RightLegColor=rgb(a.pants)
	if a.roblox_shirt_id then desc.Shirt=a.roblox_shirt_id end
	if a.roblox_pants_id then desc.Pants=a.roblox_pants_id end
	if a.roblox_face_id then desc.Face=a.roblox_face_id end
	if a.roblox_hair_id then desc.HairAccessory=tostring(a.roblox_hair_id) end
	-- Real R15 avatar generated by Roblox, not our own primitive skeleton.
	local model=Players:CreateHumanoidModelFromDescriptionAsync(desc,Enum.HumanoidRigType.R15)
	desc:Destroy()
	return model
end

local function makeActor(s,a)
	local template=avatarTemplates[a.id]
	assert(template,"Avatar not preloaded: "..a.id)
	local model=template:Clone()
	model.Name=a.name
	model.Parent=stage
	model:ScaleTo(model:GetScale()*a.body_scale)
	local hrp=model:FindFirstChild("HumanoidRootPart")
	assert(hrp,"R15 creation returned no root")
	model.PrimaryPart=hrp
	local humanoid=model:FindFirstChildOfClass("Humanoid")
	if humanoid then humanoid.DisplayDistanceType=Enum.HumanoidDisplayDistanceType.None;humanoid.AutoRotate=false end
	for _,d in ipairs(model:GetDescendants()) do
		if d:IsA("BasePart") then d.CanCollide=false;d.CanTouch=false;d.CanQuery=false;d.Anchored=(d==hrp)
		elseif d:IsA("LuaSourceContainer") then d:Destroy() end
	end
	local center,size=model:GetBoundingBox()
	local rootHeight=hrp.Position.Y-(center.Position.Y-size.Y/2)
	local motors={}
	for key,name in pairs(JOINTS) do
		local joint=model:FindFirstChild(name,true)
		if joint and joint:IsA("Motor6D") then
			motors[key]={node=joint,property="C0",base=joint.C0}
		elseif joint and joint:IsA("AnimationConstraint") and joint.Attachment0 then
			-- Transform does not move the parts in a stopped Studio editor.
			local attachment=joint.Attachment0
			motors[key]={node=attachment,property="CFrame",base=attachment.CFrame}
		end
	end
	local head=model:FindFirstChild("Head")
	local accessories={}
	for _,p in ipairs(a.accessories) do table.insert(accessories,{spec=p,parent=hrp}) end
	if head then
		for _,p in ipairs(a.face_details) do table.insert(accessories,{spec=p,parent=head}) end
		if not a.roblox_hair_id then for _,p in ipairs(a.hair) do table.insert(accessories,{spec=p,parent=head}) end end
	end
	for _,entry in ipairs(accessories) do entry.node=makePiece(entry.spec,stage,entry.parent.CFrame) end
	return {model=model,hrp=hrp,height=rootHeight,motors=motors,spec=s,accessories=accessories}
end

local function buildShot(bundle,timed)
	if stage then stage:Destroy() end
	stage=Instance.new("Folder");stage.Name="ShortForgePreview";stage.Parent=workspace
	local manifest=bundle.manifest
	local scene=byId(manifest.sets)[timed.beat.set_id]
	local cast=byId(manifest.cast)
	local props=byId(manifest.props)
	local actors={}
	Lighting.Ambient=rgb(scene.lighting):Lerp(Color3.fromRGB(140,140,140),.5)
	Lighting.OutdoorAmbient=rgb(scene.background);Lighting.Brightness=3;Lighting.ClockTime=14
	for _,p in ipairs(scene.pieces) do makePiece(p,stage,CFrame.new()) end
	for _,a in ipairs(timed.beat.actors) do actors[a.cast_id]=makeActor(a,cast[a.cast_id]) end
	local placements={}
	for _,p in ipairs(scene.objects) do table.insert(placements,p) end
	for _,p in ipairs(timed.beat.objects) do table.insert(placements,p) end
	local items={}
	for _,p in ipairs(placements) do
		items[p.object_id]={placement=p,def=props[p.object_id],state="",nodes={}}
	end
	local labels={}
	for _,spec in ipairs(timed.beat.labels) do
		local head=actors[spec.cast_id].model:FindFirstChild("Head")
		assert(head,"R15 avatar missing head")
		local bb=Instance.new("BillboardGui")
		bb.Adornee=head;bb.Size=UDim2.fromOffset(240,60);bb.StudsOffset=Vector3.new(0,2,0);bb.AlwaysOnTop=true;bb.Parent=stage
		local t=Instance.new("TextLabel",bb);t.Size=UDim2.fromScale(1,1);t.BackgroundTransparency=1;t.Text=spec.text
		t.TextColor3=rgb(spec.color);t.TextStrokeTransparency=.1;t.TextScaled=true;t.Font=Enum.Font.GothamBold
		table.insert(labels,{gui=bb,spec=spec})
	end
	local effects={}
	for _,e in ipairs(timed.beat.effects) do table.insert(effects,{spec=e,nodes={}}) end
	return {actors=actors,items=items,labels=labels,effects=effects,timed=timed}
end

local function renderFrame(shot,frame)
	local timed=shot.timed;local beat=timed.beat
	local function start(i) return math.clamp(math.ceil(timed.words[i+1].start*30),timed.start_frame,timed.end_frame-1) end
	local function finish(i) return math.clamp(math.ceil(timed.words[i+1]["end"]*30),start(i)+1,timed.end_frame) end
	local function progress(e)
		local a,b=start(e.word_start),finish(e.word_end)
		return b-a<=1 and 1 or ease((frame-a)/(b-a-1))
	end
	local function active(e) return frame>=start(e.word_start) and frame<finish(e.word_end) end
	local poses={}
	for id,a in pairs(shot.actors) do
		local initial={}
		for k,v in pairs(a.spec.initial_joints) do initial[k]=v end
		poses[id]={p=a.spec.position,y=a.spec.facing_degrees,j=initial}
	end
	for i,e in ipairs(beat.actions) do
		if frame>=start(e.word_start) then
			local pose=poses[e.actor_id];local t=progress(e);local plan=timed.motion_frames[tostring(i-1)]
			if plan then
				local s=plan.frames[math.clamp(frame-plan.start+1,1,#plan.frames)]
				pose.p=s.position;pose.y=s.yaw
				if frame<finish(e.word_end) then
					local swing=math.sin((frame-plan.start)*.34)*28*math.sin(math.pi*t)
					pose.j.left_leg={swing,0,0};pose.j.right_leg={-swing,0,0}
					pose.j.left_knee={math.max(0,-swing),0,0};pose.j.right_knee={math.max(0,swing),0,0}
					if shot.actors[e.actor_id].spec.left_hand==nil then pose.j.left_arm={-swing*.6,0,0} end
					if shot.actors[e.actor_id].spec.right_hand==nil then pose.j.right_arm={swing*.6,0,0} end
				end
			else
				if e.end_position then pose.p=mix(pose.p,e.end_position,t) end
				if e.end_facing_degrees then pose.y+=((e.end_facing_degrees-pose.y+180)%360-180)*t end
			end
			for k,v in pairs(e.joints) do pose.j[k]=mix(pose.j[k] or {0,0,0},v,t) end
			-- A dedicated native IKControl/playtest implementation is still required for reach targets.
		end
	end
	for id,a in pairs(shot.actors) do
		local pose=poses[id]
		a.model:PivotTo(CFrame.new(vec(pose.p)+Vector3.new(0,a.height,0))*CFrame.Angles(0,math.rad(pose.y),0))
		for k,j in pairs(a.motors) do j.node[j.property]=j.base*angle(pose.j[k] or {0,0,0}) end
		for _,entry in ipairs(a.accessories) do
			local c=entry.parent.CFrame*cf(entry.spec.position,entry.spec.rotation_degrees)
			if entry.node:IsA("Model") then entry.node:PivotTo(c) else
				if entry.spec.shape=="cylinder" then c*=CFrame.Angles(0,0,math.pi/2) end
				entry.node.CFrame=c
			end
		end
	end
	local owners={}
	for id,a in pairs(shot.actors) do
		if a.spec.left_hand then owners[a.spec.left_hand]={id,"LeftHand"} end
		if a.spec.right_hand then owners[a.spec.right_hand]={id,"RightHand"} end
	end
	for id,item in pairs(shot.items) do
		local p=item.placement
		local state,pos,rot=p.state,p.position,p.rotation_degrees
		for _,e in ipairs(beat.state_changes) do if e.object_id==id and frame>=start(e.word_index) then state=e.state end end
		for _,e in ipairs(beat.prop_moves) do if e.object_id==id and frame>=start(e.word_start) then pos=mix(pos,e.end_position,progress(e));rot=mix(rot,e.end_rotation_degrees,progress(e)) end end
		for _,e in ipairs(beat.hand_changes) do
			if e.object_id==id and frame>=start(e.word_index) then
				owners[id]=e.cast_id and {e.cast_id,e.hand=="left" and "LeftHand" or "RightHand"} or nil
				pos=e.position;rot=e.rotation_degrees
			end
		end
		local origin=CFrame.new()
		if owners[id] then
			local owner=owners[id];local hand=shot.actors[owner[1]].model:FindFirstChild(owner[2])
			assert(hand,"Missing native R15 hand");origin=hand.CFrame
		end
		local anchor=origin*cf(pos,rot)
		if item.state~=state then
			for _,entry in ipairs(item.nodes) do entry.node:Destroy() end
			item.nodes={};item.state=state
			for _,p2 in ipairs(item.def.states[state]) do table.insert(item.nodes,{node=makePiece(p2,stage,anchor),spec=p2}) end
		end
		for _,entry in ipairs(item.nodes) do
			local c=anchor*cf(entry.spec.position,entry.spec.rotation_degrees)
			if entry.node:IsA("Model") then entry.node:PivotTo(c) else
				if entry.spec.shape=="cylinder" then c*=CFrame.Angles(0,0,math.pi/2) end
				entry.node.CFrame=c
			end
		end
	end
	for _,entry in ipairs(shot.labels) do entry.gui.Enabled=active(entry.spec) end
	for _,e in ipairs(shot.effects) do
		if active(e.spec) and #e.nodes==0 then
			for _,p in ipairs(e.spec.pieces) do table.insert(e.nodes,makePiece(p,stage,CFrame.new())) end
		elseif not active(e.spec) then
			for _,n in ipairs(e.nodes) do n:Destroy() end;e.nodes={}
		end
	end
	local cam=workspace.CurrentCamera
	local c=beat.camera;local t=(frame-timed.start_frame)/math.max(1,timed.end_frame-timed.start_frame-1)
	local pos=c.end_position and mix(c.position,c.end_position,t) or c.position
	local look=c.end_look_at and mix(c.look_at,c.end_look_at,t) or c.look_at
	cam.CameraType=Enum.CameraType.Scriptable;cam.FieldOfView=c.fov_degrees;cam.CFrame=CFrame.lookAt(vec(pos),vec(look))
end

local function runPreview(singleFrame)
	if running then return end
	local ok,err=pcall(function()
		assert(game.PlaceId==0,"Open a new unsaved local place; do not run in a published place.")
		assert(not game:GetService("RunService"):IsRunning(),"Stop playtest before starting preview.")
		assert(url.Text:match("^http://127%.0%.0%.1:%d+/preview$"),"Only the local preview endpoint is allowed.")
		clean()
		local response=HttpService:RequestAsync({Url=url.Text,Method="GET",Headers={["X-ShortForge-Token"]=token.Text}})
		assert(response.Success,"Preview bridge request failed: "..response.StatusCode)
		local bundle=HttpService:JSONDecode(response.Body)
		assert(bundle.version==1 and bundle.fps==30,"Invalid preview format")
		STUDS=bundle.studs_per_meter
		local cam=workspace.CurrentCamera;assert(cam,"No Studio camera")
		cameraBefore=cam.CFrame;cameraTypeBefore=cam.CameraType;fovBefore=cam.FieldOfView
		lightBefore={Lighting.Ambient,Lighting.OutdoorAmbient,Lighting.Brightness,Lighting.ClockTime}
		hideTemplate()
		running=true;generation+=1;local mine=generation
		for _,a in ipairs(bundle.manifest.cast) do
			status.Text="Preloading R15 avatar: "..a.name
			local model=prepareAvatar(a)
			if not running or mine~=generation then model:Destroy();return end
			avatarTemplates[a.id]=model
		end
		if singleFrame then
			local number=tonumber(shotIndex.Text);local index=tonumber(frameIndex.Text)
			assert(number and number%1==0 and bundle.timeline[number],"Invalid one-based shot number")
			local timed=bundle.timeline[number]
			assert(index and index%1==0 and index>=0 and index<timed.end_frame-timed.start_frame,"Invalid zero-based local frame")
			local shot=buildShot(bundle,timed)
			renderFrame(shot,timed.start_frame+index)
			running=false
			status.Text=string.format("Frozen shot %d / frame %d. Actual viewport size is not controlled.",number,index)
			return
		end
		local expectedTotal=0;local actualTotal=0;local lateFrames=0;local buildTotal=0
		for _,timed in ipairs(bundle.timeline) do
			if not running or mine~=generation then break end
			status.Text="Loading real R15 avatars: "..timed.beat.id
			local buildStart=os.clock();local shot=buildShot(bundle,timed);buildTotal+=os.clock()-buildStart
			local begin=os.clock()
			for frame=timed.start_frame,timed.end_frame-1 do
				if not running or mine~=generation then break end
				renderFrame(shot,frame)
				status.Text=timed.beat.text.."\nPreview only; timing not capture-verified."
				local waitFor=begin+(frame-timed.start_frame+1)/30-os.clock()
				if waitFor<0 then lateFrames+=1 end
				task.wait(math.max(0,waitFor))
			end
			expectedTotal+=(timed.end_frame-timed.start_frame)/30
			actualTotal+=os.clock()-begin
		end
		if mine==generation then
			running=false
			status.Text=string.format("Preview: %.2fs expected / %.2fs playback, %.2fs build, %d late callbacks. Not capture FPS.",expectedTotal,actualTotal,buildTotal,lateFrames)
			print("ShortForge timing: "..status.Text)
		end
	end)
	if not ok then clean();status.Text=tostring(err);warn(err) end
end
play.MouseButton1Click:Connect(function() runPreview(false) end)
inspect.MouseButton1Click:Connect(function() runPreview(true) end)
