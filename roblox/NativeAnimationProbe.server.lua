-- Optional Studio playtest only. Put this Script in ServerScriptService of a disposable local place.
-- Set RigName and AnimationId attributes on this Script to an existing R15 model and a permitted animation.
local rigName=script:GetAttribute("RigName")
local assetId=script:GetAttribute("AnimationId")
assert(type(rigName)=="string" and rigName~="","Set RigName to the exact native R15 model name")
assert(type(assetId)=="number" and assetId>0 and assetId%1==0,"Set AnimationId to an approved animation ID")
local container=workspace:FindFirstChild("ShortForgePreview") or workspace
local rig=container:FindFirstChild(rigName)
assert(rig and rig:IsA("Model"),"Rig not found")
local humanoid=rig:FindFirstChildOfClass("Humanoid")
assert(humanoid and humanoid.RigType==Enum.HumanoidRigType.R15,"Use R15")
local animator=humanoid:FindFirstChildOfClass("Animator") or Instance.new("Animator",humanoid)
local clip=Instance.new("Animation");clip.AnimationId="rbxassetid://"..tostring(assetId)
local track=animator:LoadAnimation(clip)
track.Priority=Enum.AnimationPriority.Action
track.Looped=true
track:Play(.15,1,1)
local deadline=os.clock()+8
repeat task.wait(.1) until track.Length>0 or os.clock()>deadline
assert(track.Length>0 and track.IsPlaying,"Native animation could not load; check permission and Studio Output")
print("ShortForge native clip loaded: duration "..track.Length.."s; visually inspect the R15 animation")
task.wait(5)
track:Stop(.15)
clip:Destroy()
