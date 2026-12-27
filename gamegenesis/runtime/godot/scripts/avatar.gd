extends Node3D
## Expression-driven 3D face. Procedural proxy by default; optional imported rig uses canonical blendshapes.
const V=preload("res://scripts/visual.gd")
var brows:Array[MeshInstance3D]=[]
var eyes:Array[MeshInstance3D]=[]
var mouth:MeshInstance3D
var head:Node3D
var rig_meshes:Array[MeshInstance3D]=[]
var mood:Dictionary={}
var weights:Dictionary={}
var t:float=0.0
var left_arm:Node3D
var right_arm:Node3D
var left_leg:Node3D
var right_leg:Node3D
var walking:float=0.0
var procedural: bool=true
var track:Array=[]
var track_elapsed:float=0.0
var track_index:int=0
var track_active:bool=false
var track_applied:bool=false
func load_track(path:String)->bool:
	if not FileAccess.file_exists(path):return false
	var f=FileAccess.open(path,FileAccess.READ)
	if f==null or f.get_length()>32*1024*1024:return false
	var data=JSON.parse_string(f.get_as_text())
	if not data is Dictionary or data.get("schema")!="genesis.face.v1" or not data.get("frames") is Array or data.frames.is_empty():return false
	var prev:float=-1
	for frame in data.frames:
		if not frame is Dictionary or not frame.get("time_ms") is float or float(frame.time_ms)<=prev or not frame.get("weights") is Dictionary:return false
		prev=float(frame.time_ms)
	track=data.frames;return true
func start_track()->void:
	if not track.is_empty():track_active=true;track_index=0;track_elapsed=float(track[0].time_ms)
func stop_track()->void:track_active=false
func tick_track(dt:float)->void:
	if not track_active:return
	track_elapsed+=dt*1000.0
	while track_index+1<track.size() and float(track[track_index+1].time_ms)<=track_elapsed:track_index+=1
	var a:Dictionary=track[track_index]
	var b:Dictionary=track[mini(track_index+1,track.size()-1)]
	var ratio:float=clampf((track_elapsed-float(a.time_ms))/maxf(1,float(b.time_ms)-float(a.time_ms)),0,1)
	var result:Dictionary={}
	for key in a.weights.keys():result[key]=lerpf(float(a.weights[key]),float(b.weights.get(key,0.0)),ratio)
	mood=result;track_applied=true
	if track_index==track.size()-1:track_active=false
func setup(color:Color,use_imported:bool=false)->void:
	if use_imported and ResourceLoader.exists("res://assets/character.glb"):
		var resource=load("res://assets/character.glb")
		if resource is PackedScene:
			var rig=resource.instantiate();add_child(rig);collect_rig(rig);procedural=false;return
	var skin=V.material(Color("b67c55"));var suit=V.material(color,.18);var trim=V.material(Color("ad7843"),.35);var dark=V.material(Color("172227"));var white=V.material(Color("e7dbcf"));var black=V.material(Color("30251e"));var lip=V.material(Color("783b32"))
	V.sphere(self,Vector3(0,.28,0),Vector3(.69,.79,.42),suit)
	V.box(self,Vector3(0,.24,-.215),Vector3(.29,.39,.07),trim)
	for sign_value in [-1,1]:
		var side:float=float(sign_value)
		var arm=Node3D.new();add_child(arm);arm.position=Vector3(side*.43,.54,0);V.sphere(arm,Vector3(0,-.27,0),Vector3(.21,.68,.21),suit);V.sphere(arm,Vector3(0,-.60,0),Vector3(.19,.19,.19),dark)
		var leg=Node3D.new();add_child(leg);leg.position=Vector3(side*.18,-.05,0);V.sphere(leg,Vector3(0,-.33,0),Vector3(.24,.65,.24),suit);V.box(leg,Vector3(0,-.65,-.045),Vector3(.25,.20,.36),dark)
		if side<0:left_arm=arm;left_leg=leg
		else:right_arm=arm;right_leg=leg
	head=Node3D.new();add_child(head);head.position=Vector3(0,.94,0)
	V.sphere(head,Vector3.ZERO,Vector3(.49,.65,.46),skin);V.sphere(head,Vector3(0,.20,.015),Vector3(.50,.27,.47),black)
	V.sphere(head,Vector3(0,-.02,-.22),Vector3(.11,.12,.12),skin)
	for side in [-1,1]:
		var x:float=float(side)*.115
		var e=V.sphere(head,Vector3(x,.03,-.203),Vector3(.155,.075,.065),white);eyes.append(e);V.sphere(e,Vector3(0,0,-.44),Vector3(.34,.65,.35),black)
		var b=V.sphere(head,Vector3(x,.13,-.205),Vector3(.155,.038,.04),black);brows.append(b)
	mouth=V.sphere(head,Vector3(0,-.147,-.205),Vector3(.17,.045,.055),lip)

func collect_rig(n:Node)->void:
	if n is MeshInstance3D and n.mesh is ArrayMesh and n.get_blend_shape_count()>0:rig_meshes.append(n)
	for child in n.get_children():collect_rig(child)

func set_expression(preset:Dictionary)->void:
	mood=preset.duplicate()

func set_walking(value:float)->void:walking=clampf(value,0.0,1.0)
func val(k:String)->float:return float(weights.get(k,0.0))
func _process(dt:float)->void:
	t+=dt
	tick_track(dt)
	# Exponential easing, temporal blink and independent L/R scalar values.
	var alpha:float=1.0-exp(-dt*10.0)
	for k in weights.keys():weights[k]=lerpf(float(weights[k]),float(mood.get(k,0.0)),alpha)
	for k in mood.keys():
		if not weights.has(k):weights[k]=float(mood[k])*alpha
	var blink:float=maxf(0.0,1.0-absf(fmod(t,4.3)-4.12)/.12)
	if not procedural:
		for mesh in rig_meshes:
			for i in mesh.get_blend_shape_count():
				var name_key:String=str(mesh.mesh.get_blend_shape_name(i))
				var w:float=val(name_key)
				if name_key.begins_with("eyeBlink"):w=maxf(w,blink)
				mesh.set_blend_shape_value(i,clampf(w,0,1))
		return
	if mouth==null:return
	var smile:float=(val("mouthSmileLeft")+val("mouthSmileRight"))*.5
	var jaw:float=val("jawOpen")
	var frown:float=(val("mouthFrownLeft")+val("mouthFrownRight"))*.5
	mouth.scale=Vector3(.17+.055*smile,.045+.11*jaw+.022*frown,.055);mouth.position.y=-.147-.045*jaw+.012*smile
	for i in range(2):
		var suffix:String="Left" if i==0 else "Right"
		var down:float=val("browDown"+suffix);var up:float=maxf(val("browInnerUp"),val("browOuterUp"+suffix))
		brows[i].position.y=.13+.055*up-.045*down;brows[i].rotation.z=(1.0 if i==0 else -1.0)*(.35*down-.24*up)
		eyes[i].scale.y=.075*(1.0+.55*val("eyeWide"+suffix))*(1.0-maxf(blink,val("eyeBlink"+suffix))*.94)
	var stride:float=sin(t*9.0)*.55*walking
	left_leg.rotation.x=stride;right_leg.rotation.x=-stride;left_arm.rotation.x=-stride*.7;right_arm.rotation.x=stride*.7
