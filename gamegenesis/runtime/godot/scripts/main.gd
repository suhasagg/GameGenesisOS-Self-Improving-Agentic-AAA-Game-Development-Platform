extends Node3D
## Fully playable generated vertical slice: explore, speak, fight, retrieve, extract.
const V=preload("res://scripts/visual.gd")
const Avatar=preload("res://scripts/avatar.gd")
const GameState=preload("res://scripts/state.gd")
var config:Dictionary
var state=GameState.new()
var player:CharacterBody3D
var avatar:Node3D
var guide:Node3D
var guide_face:Node3D
var cam:Camera3D
var gate:Node3D
var markers:Dictionary={}
var enemies:Array[Dictionary]=[]
var marker_nodes:Dictionary={}
var hp_label:Label
var objective_label:Label
var inventory_label:Label
var prompt_label:Label
var message_label:Label
var title_label:Label
var progress:ProgressBar
var dialogue_index:int=-1
var dialogue_text:String=""
var attack_timer:float=0.0
var message_time:float=0.0
var camera_yaw:float=0.0
var camera_pitch:float=.38
var mouse_drag:bool=false
var bot:bool=false
var test_report:String=""
var test_ticks:int=0
var test_finish:bool=false
var test_start:Vector3
var test_dialogue:bool=false
var test_attack_count:int=0
var test_gate_blocked:bool=false
var test_gate_open:bool=false
var test_min_health:int=100
var elapsed:float=0.0
var objective_names:Array[String]=["beacon","guide","defeat","relic","extract"]
var save_path:String="user://genesis_save.json"

func _ready()->void:
	var args=OS.get_cmdline_user_args()
	bot="--playtest" in args
	if "--report" in args:
		var i=args.find("--report");if i+1<args.size():test_report=args[i+1]
	if bot:save_path="user://genesis_playtest_save.json"
	var f=FileAccess.open("res://game.json",FileAccess.READ)
	if f==null:push_error("Missing game.json");get_tree().quit(2);return
	var parsed=JSON.parse_string(f.get_as_text())
	if not parsed is Dictionary or parsed.get("schema")!="genesis.playable.v1":push_error("Invalid game manifest");get_tree().quit(2);return
	config=parsed;state.initialize(config);setup_input();build_world();build_player();build_npcs();build_hud();refresh()
	if not bot:save_path="user://genesis_%s_%d_%s.json"%[str(config.manifest_id).substr(0,16),int(config.seed),str(config.difficulty)]
	test_start=player.position
	if bot:print("GENESIS_PLAYTEST_START seed=",config.seed)

func bind_action(action:String,keys:Array)->void:
	if not InputMap.has_action(action):InputMap.add_action(action)
	for key in keys:
		var e=InputEventKey.new();e.physical_keycode=key;InputMap.action_add_event(action,e)
func setup_input()->void:
	bind_action("forward",[KEY_W,KEY_UP]);bind_action("back",[KEY_S,KEY_DOWN]);bind_action("left",[KEY_A,KEY_LEFT]);bind_action("right",[KEY_D,KEY_RIGHT]);bind_action("jump",[KEY_SPACE]);bind_action("interact",[KEY_E]);bind_action("attack",[KEY_F]);bind_action("heal",[KEY_H]);bind_action("save",[KEY_F5]);bind_action("load",[KEY_F9]);bind_action("restart",[KEY_R]);bind_action("cam_left",[KEY_Q]);bind_action("cam_right",[KEY_C])

func as_position(p:Array,y:float=0.0)->Vector3:return Vector3(float(p[0]),y,float(p[1]))
func marker(name_key:String,y:float=0.0)->Vector3:return as_position(config.markers[name_key],y)
func mat(c:String,metal:float=0.0,glow:float=0.0)->StandardMaterial3D:return V.material(Color(c),metal,glow)
func label3d(text:String,where:Vector3,col:Color=Color.WHITE)->Label3D:
	var l=Label3D.new();l.text=text;l.font_size=34;l.pixel_size=.009;l.modulate=col;l.outline_size=5;l.billboard=BaseMaterial3D.BILLBOARD_ENABLED;add_child(l);l.position=where;return l

func build_world()->void:
	var palette:Dictionary=config.get("palette",{})
	var wo=WorldEnvironment.new();var env=Environment.new();env.background_mode=Environment.BG_COLOR;env.background_color=Color(str(palette.get("sky","273a49")));env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR;env.ambient_light_color=Color("b8dbe5");env.ambient_light_energy=.7;env.fog_enabled=true;env.fog_light_color=Color(str(palette.get("fog","526e75")));env.fog_density=.014;wo.environment=env;add_child(wo)
	var sun=DirectionalLight3D.new();add_child(sun);sun.rotation_degrees=Vector3(-48,-30,0);sun.light_color=Color(str(palette.get("sun","ffd6af")));sun.light_energy=1.5;sun.shadow_enabled=true
	var floor_mat=mat(str(palette.get("ground","333f42")),.15);var road=mat(str(palette.get("road","536368")),.13);var dark=mat("283136",.2);var bronze=mat("8e673c",.45);var stone=mat(str(palette.get("stone","606b63")));var moss=mat("435d42");var trunk=mat("504237");var leaf=mat(str(palette.get("foliage","375b47")));var glow=mat("54dcca",.2,.85);var warm=mat("ffb254",.2,.85)
	V.box(self,Vector3(0,-.27,-30.5),Vector3(20,.5,87),floor_mat,true)
	# Walkable central road and three distinct districts, physical world boundaries.
	for zone in config.zones:
		var z:float=float(zone.z)
		var color:Material=road if zone.theme=="industrial" else (dark if zone.theme=="expedition" else stone)
		V.box(self,Vector3(0,-.014,z),Vector3(8,.05,25),color)
		for side in [-1,1]:
			V.box(self,Vector3(float(side)*9.85,1.0,z),Vector3(.3,2.0,30.0),dark,true)
			for j in range(5):
				var line_z:float=z-10+float(j)*5
				V.box(self,Vector3(float(side)*3.7,.025,line_z),Vector3(.09,.04,2.1),warm if zone.theme=="expedition" else glow)
		label3d(str(zone.id).to_upper(),Vector3(0,3.1,z+10),Color("d8e2dc"))
	V.box(self,Vector3(0,1.0,12.95),Vector3(20,2,.4),dark,true);V.box(self,Vector3(0,1.0,-73.9),Vector3(20,2,.4),dark,true)
	# Side props derive directly from seeded 3D level data; collider volumes match the layout agent.
	for p in config.props:
		var w:float=float(p.width);var d:float=float(p.depth);var h:float=float(p.height);var base=Vector3(float(p.x),h*.5,float(p.z))
		var c:Material=bronze if p.kind=="crate" or p.kind=="barrel" else stone
		var base_node=V.box(self,base,Vector3(w,h,d),c,bool(p.collider));base_node.rotation.y=float(p.rotation)
		match str(p.kind):
			"tree":
				base_node.get_child(1).material_override=trunk
				V.sphere(self,base+Vector3(0,h*.48,0),Vector3(w*2.2,h*.75,d*2.2),leaf)
			"lamp":
				V.sphere(self,base+Vector3(0,h*.52,0),Vector3(.37,.37,.37),warm)
				var l=OmniLight3D.new();add_child(l);l.position=base+Vector3(0,h*.55,0);l.light_color=Color("ffc27a");l.light_energy=1.5;l.omni_range=6
			"ruin","rock":V.box(self,base+Vector3(0,h*.49,0),Vector3(w*1.1,.15,d*1.1),moss)
			_:V.box(self,base+Vector3(0,h*.22,-d*.52),Vector3(w*.84,.08,.055),glow)
	# Original industrial portal, expedition canopy and monumental ruin arch.
	for z in [-12.0,-36.0,-60.0]:
		for side in [-1,1]:V.box(self,Vector3(float(side)*4.7,2.5,z),Vector3(.9,5,.85),stone,true)
		V.box(self,Vector3(0,4.8,z),Vector3(10,.8,1.12),stone,true)
	gate=V.box(self,Vector3(0,1.15,-36),Vector3(19.5,2.3,.45),mat("966739",.45),true)
	label3d("CLEARANCE REQUIRED",Vector3(0,2.5,-36.5),Color("ffc27a"))
	for role in ["beacon","guide","relic","extract"]:
		markers[role]=marker(role)
		var tint:Material=warm if role=="beacon" or role=="extract" else glow
		var n=Node3D.new();add_child(n);n.position=marker(role)
		V.cylinder(n,Vector3(0,.25,0),.53,.45,dark)
		var sphere=V.sphere(n,Vector3(0,.87,0),Vector3(.31,.5,.31),tint);marker_nodes[role]=sphere
		label3d(str(role).to_upper(),n.position+Vector3(0,1.6,0),Color("8fe3da"))
	# Decorative accessible scenery beyond obstacles, non-colliding and bounded.
	for i in range(18):
		var side:float=-1.0 if i%2==0 else 1.0
		var z:float=-72+float(i)*4.8
		V.sphere(self,Vector3(side*(12+float(i%3)),.4,z),Vector3(4,3+float(i%4),5),stone if z>-38 else moss)

func build_player()->void:
	player=CharacterBody3D.new();player.name="Player";add_child(player);player.position=as_position(config.spawn,.95);player.floor_snap_length=.25
	var shape=CapsuleShape3D.new();shape.radius=.33;shape.height=1.7;var c=CollisionShape3D.new();c.shape=shape;player.add_child(c)
	avatar=Avatar.new();player.add_child(avatar);avatar.position.y=.03;avatar.setup(Color("574b3e"),false)
	cam=Camera3D.new();add_child(cam);cam.fov=66;cam.current=true;update_camera(1.0)

func build_npcs()->void:
	guide=Node3D.new();add_child(guide);guide.position=marker("guide",.96)+Vector3(1.6,0,-.3)
	guide_face=Avatar.new();guide.add_child(guide_face);guide_face.setup(Color("345c61"),ResourceLoader.exists("res://assets/character.glb"));guide_face.rotation.y=PI
	guide_face.load_track("res://assets/face-track.json")
	label3d(str(config.guide.name),guide.position+Vector3(0,1.55,0),Color("9be2d3"))
	for spec in config.enemies:
		var body=CharacterBody3D.new();add_child(body);body.position=Vector3(float(spec.x),.8,float(spec.z));body.name=str(spec.id)
		var s=SphereShape3D.new();s.radius=.5;var c=CollisionShape3D.new();c.shape=s;body.add_child(c)
		var frame=V.sphere(body,Vector3.ZERO,Vector3(.93,.72,.93),mat("475862",.7));V.sphere(frame,Vector3(0,0,-.48),Vector3(.36,.28,.18),mat("ff6c46",.25,1.3));V.box(body,Vector3(0,.08,0),Vector3(1.4,.1,.24),mat("283b43",.7))
		enemies.append({"id":str(spec.id),"body":body,"hp":int(spec.hp),"max_hp":int(spec.hp),"damage":int(spec.damage),"cooldown":0.0,"start":body.position})

func new_label(parent:Node,font_size:int,col:Color=Color.WHITE)->Label:
	var l=Label.new();l.add_theme_font_size_override("font_size",font_size);l.add_theme_color_override("font_color",col);parent.add_child(l);return l
func panel_style()->StyleBoxFlat:
	var style=StyleBoxFlat.new();style.bg_color=Color(0.045,.075,.085,.88);style.border_color=Color("557374");style.set_border_width_all(1);style.set_corner_radius_all(9);style.content_margin_left=18;style.content_margin_right=18;style.content_margin_top=12;style.content_margin_bottom=12;return style
func build_hud()->void:
	var layer=CanvasLayer.new();add_child(layer);var root=Control.new();layer.add_child(root);root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT);root.mouse_filter=Control.MOUSE_FILTER_IGNORE
	var top=PanelContainer.new();root.add_child(top);top.position=Vector2(24,20);top.custom_minimum_size=Vector2(420,128);top.add_theme_stylebox_override("panel",panel_style());var col=VBoxContainer.new();top.add_child(col)
	title_label=new_label(col,23,Color("dce9d9"));title_label.text=str(config.title).to_upper();objective_label=new_label(col,17,Color("f0c98e"));objective_label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;objective_label.custom_minimum_size=Vector2(385,44)
	progress=ProgressBar.new();progress.max_value=5;progress.show_percentage=false;progress.custom_minimum_size=Vector2(0,8);col.add_child(progress)
	var right=PanelContainer.new();root.add_child(right);right.set_anchors_preset(Control.PRESET_TOP_RIGHT);right.offset_left=-286;right.offset_right=-24;right.offset_top=20;right.add_theme_stylebox_override("panel",panel_style());var rc=VBoxContainer.new();right.add_child(rc);hp_label=new_label(rc,20,Color("9cdec5"));inventory_label=new_label(rc,16)
	var bottom=PanelContainer.new();root.add_child(bottom);bottom.set_anchors_preset(Control.PRESET_BOTTOM_WIDE);bottom.offset_left=24;bottom.offset_right=-24;bottom.offset_top=-110;bottom.offset_bottom=-22;bottom.add_theme_stylebox_override("panel",panel_style());var bc=VBoxContainer.new();bottom.add_child(bc);prompt_label=new_label(bc,17,Color("9ce4d6"));message_label=new_label(bc,16,Color("f4dba9"));var controls=new_label(bc,13,Color("a8b5ba"));controls.text="WASD / arrows  Move   |   Q/C  Camera   |   Space  Jump   |   E  Interact   |   F  Attack   |   H  Heal   |   F5/F9  Save/Load   |   R  Restart"

func refresh()->void:
	if hp_label==null:return
	hp_label.text="VITALS  %d / %d"%[state.hp,state.max_hp]
	inventory_label.text="Medkit: %d   Relic: %s\nGuardians: %d / %d"%[state.kits,"secured" if state.relic else "—",state.defeated.size(),state.total_enemies]
	progress.value=state.stage
	if state.dead:objective_label.text="EXPEDITION FAILED • R to restart or F9 to load"
	elif state.stage==5:objective_label.text="MISSION COMPLETE • Artifact recovered"
	else:objective_label.text="OBJECTIVE %d / 5\n%s"%[state.stage+1,str(config.objectives[state.stage])]
	if gate!=null:gate.visible=state.stage<2;var c=gate.get_child(0) as CollisionShape3D;c.set_deferred("disabled",state.stage>=2)
	for role in marker_nodes.keys():marker_nodes[role].visible=state.stage<5 and role==objective_names[state.stage]
	if state.stage>=3:
		for e in enemies:
			if is_instance_valid(e.body):e.body.visible=false;var c=e.body.get_child(0) as CollisionShape3D;c.set_deferred("disabled",true)
	message_label.text=dialogue_text if dialogue_index>=0 else (message_label.text if message_time>0 else "")

func announce(text:String,seconds:float=3.0)->void:
	message_label.text=text;message_time=seconds
func closest_target()->String:
	if state.dead or state.stage>=5:return ""
	var role=objective_names[state.stage]
	if role=="defeat":return ""
	if player.position.distance_to(marker(role,.9))<2.3:return role
	return ""
func try_interact()->void:
	var target=closest_target()
	if target=="":announce("Move closer to the active objective.");return
	if target=="guide":
		var lines:Array=config.guide.dialogue
		if dialogue_index+1<lines.size():
			dialogue_index+=1;var line:Dictionary=lines[dialogue_index];dialogue_text=str(config.guide.name)+": "+str(line.line)+"  [E: continue]";guide_face.set_expression(config.face_presets.get(line.emotion,{}));
			if dialogue_index==0:guide_face.start_track()
			test_dialogue=true;refresh();return
		dialogue_index=-1;dialogue_text="";guide_face.stop_track();guide_face.set_expression(config.face_presets.get("neutral",{}))
	if state.interact(target):
		var text:String="Objective complete."
		if target=="beacon":text="Signal triangulated. Visit the field guide."
		elif target=="guide":text="Clearance granted. Guardians ahead."
		elif target=="relic":text="Relic secured. Return to the hub."
		elif target=="extract":text="MISSION COMPLETE — Relic Signal recovered."
		announce(text);refresh()

func attack()->void:
	if state.stage!=2 or state.dead or attack_timer>0:return
	attack_timer=.45
	var best:Dictionary={};var dist:float=2.2
	for e in enemies:
		if e.id in state.defeated:continue
		var d:float=player.position.distance_to(e.body.position)
		if d<dist:dist=d;best=e
	if best.is_empty():announce("Move within striking range.",.8);return
	test_attack_count+=1;best.hp=maxi(0,int(best.hp)-int(config.player.attack_damage));announce("Guardian hit • %d HP"%int(best.hp),1.0)
	if best.hp==0:
		state.defeat(best.id);best.body.visible=false;var c=best.body.get_child(0) as CollisionShape3D;c.set_deferred("disabled",true);announce("Guardian disabled.");refresh()

func tick_enemies(dt:float)->void:
	if state.stage!=2 or state.dead:return
	for e in enemies:
		if e.id in state.defeated:continue
		var b:CharacterBody3D=e.body;var diff:Vector3=player.position-b.position;diff.y=0
		e.cooldown=maxf(0,float(e.cooldown)-dt)
		if diff.length()<9.0:
			b.velocity=diff.normalized()*2.25 if diff.length()>1.35 else Vector3.ZERO
			b.move_and_slide()
			if diff.length()<1.65 and e.cooldown<=0:e.cooldown=1.15;state.damage(int(e.damage));test_min_health=mini(test_min_health,state.hp);refresh()

func write_save()->bool:
	if state.dead:return false
	var temp=save_path+".tmp";var f=FileAccess.open(temp,FileAccess.WRITE)
	if f==null:return false
	f.store_string(JSON.stringify(state.snapshot(int(config.seed),player.position)));f.flush();f.close()
	var err=DirAccess.rename_absolute(temp,save_path)
	if err!=OK:
		# Do not destroy last known good save if the platform cannot replace it atomically.
		DirAccess.remove_absolute(temp);return false
	announce("Expedition saved.");return true
func read_save()->bool:
	if not FileAccess.file_exists(save_path):return false
	var f=FileAccess.open(save_path,FileAccess.READ)
	if f==null or f.get_length()>16384:return false
	var data=JSON.parse_string(f.get_as_text())
	if not data is Dictionary or not state.restore(data,int(config.seed)):return false
	player.position=Vector3(float(data.position[0]),float(data.position[1]),float(data.position[2]));player.velocity=Vector3.ZERO;dialogue_index=-1;dialogue_text="";reset_enemies();refresh();announce("Expedition restored.");return true
func reset_enemies()->void:
	for e in enemies:
		e.hp=e.max_hp;e.cooldown=0.0;e.body.position=e.start;e.body.velocity=Vector3.ZERO;var alive:bool=e.id not in state.defeated;e.body.visible=alive;var c=e.body.get_child(0) as CollisionShape3D;c.set_deferred("disabled",not alive)
func restart()->void:
	state=GameState.new();state.initialize(config);player.position=as_position(config.spawn,.95);player.velocity=Vector3.ZERO;dialogue_index=-1;dialogue_text="";reset_enemies();refresh();announce("New expedition started.")

func _unhandled_input(event:InputEvent)->void:
	if bot:return
	if event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_RIGHT:mouse_drag=event.pressed
	if event is InputEventMouseMotion and mouse_drag:
		camera_yaw-=event.relative.x*.004;camera_pitch=clampf(camera_pitch-event.relative.y*.003,.18,.8)
	if event.is_action_pressed("interact"):try_interact()
	if event.is_action_pressed("attack"):attack()
	if event.is_action_pressed("heal"):
		if state.heal(int(config.player.heal_amount)):announce("Medkit used.");refresh()
	if event.is_action_pressed("save") and not write_save():announce("Unable to save.")
	if event.is_action_pressed("load") and not read_save():announce("No valid save for this mission.")
	if event.is_action_pressed("restart"):restart()

func update_camera(dt:float)->void:
	var offset=Vector3(sin(camera_yaw)*6.4,2.0+camera_pitch*4.0,cos(camera_yaw)*6.4)
	var target=player.position+Vector3(0,.55,0)
	# Clip camera against physical geometry to reduce wall occlusion. Ignore player.
	var query=PhysicsRayQueryParameters3D.create(target,target+offset);query.exclude=[player.get_rid()];var hit=get_world_3d().direct_space_state.intersect_ray(query)
	var desired:Vector3=target+offset
	if not hit.is_empty():desired=hit.position+(target-hit.position).normalized()*.2
	cam.position=cam.position.lerp(desired,clampf(dt*12.0,0.0,1.0));cam.look_at(target,Vector3.UP)

func bot_direction()->Vector3:
	var pos:Vector3=player.position
	if state.dead or state.stage>=5:return Vector3.ZERO
	# Actual world simulation uses the same interactions/combat/physics as human play.
	var target:Vector3
	if state.stage==2:
		var found:bool=false
		for e in enemies:
			if e.id not in state.defeated:target=e.body.position;found=true;break
		if not found:return Vector3.ZERO
		if pos.distance_to(target)<2.05:attack();return Vector3.ZERO
	else:
		target=marker(objective_names[state.stage],pos.y)
		if pos.distance_to(target)<1.55:try_interact();return Vector3.ZERO
	var d:Vector3=target-pos;d.y=0
	return d.normalized() if d.length()>.05 else Vector3.ZERO

func _physics_process(dt:float)->void:
	if player==null:return
	elapsed+=dt;attack_timer=maxf(0,attack_timer-dt);message_time=maxf(0,message_time-dt)
	if message_time==0 and dialogue_index<0:message_label.text=""
	var dir=Vector3.ZERO
	if bot:dir=bot_direction()
	elif not state.dead and state.stage<5 and dialogue_index<0:
		camera_yaw+=Input.get_axis("cam_left","cam_right")*dt*1.6
		var input=Input.get_vector("left","right","forward","back");dir=Vector3(input.x,0,input.y).rotated(Vector3.UP,camera_yaw)
	if state.dead or state.stage==5:dir=Vector3.ZERO
	var speed:float=float(config.player.walk_speed)*(1.3 if bot else 1.0)
	player.velocity.x=dir.x*speed;player.velocity.z=dir.z*speed
	if not player.is_on_floor():player.velocity.y-=9.8*dt
	elif Input.is_action_just_pressed("jump") and not bot:player.velocity.y=4.5
	else:player.velocity.y=0
	player.move_and_slide()
	if dir.length()>.1:avatar.rotation.y=lerp_angle(avatar.rotation.y,atan2(-dir.x,-dir.z),clampf(dt*12,0,1))
	avatar.set_walking(dir.length())
	var diff:Vector3=player.position-guide.position;guide_face.rotation.y=lerp_angle(guide_face.rotation.y,atan2(-diff.x,-diff.z),clampf(dt*5,0,1))
	tick_enemies(dt);update_camera(dt)
	if player.position.y< -3.0:state.damage(state.max_hp);refresh()
	if not bot:
		var active=closest_target();prompt_label.text="E • interact / continue" if active!="" else ("F • attack nearby guardian" if state.stage==2 else "Follow the active objective marker")
	if bot:
		test_ticks+=1
		if test_ticks==5 or (state.stage>=2 and not test_gate_open):
			var ray=PhysicsRayQueryParameters3D.create(Vector3(0,1,-35),Vector3(0,1,-37));var hit=get_world_3d().direct_space_state.intersect_ray(ray)
			if state.stage<2:test_gate_blocked=not hit.is_empty() and hit.collider==gate
			else:test_gate_open=hit.is_empty() or hit.collider!=gate
		if state.hp<45:state.heal(int(config.player.heal_amount));refresh()
		if state.dead or test_ticks>14000:finish_test(false,"timeout or player defeated")
		elif state.stage==5:finish_test(true,"completed")

func finish_test(completed:bool,reason:String)->void:
	if test_finish:return
	test_finish=true
	var save_ok:bool=false
	if completed:
		save_ok=write_save() and read_save() and state.stage==5 and state.relic
		DirAccess.remove_absolute(save_path)
	var checks={"full_quest_loop":completed,"physical_traversal":test_start.distance_to(player.position)>20,"dialogue_and_expression":test_dialogue,"combat":test_attack_count>=state.total_enemies,"all_guardians_defeated":state.defeated.size()==state.total_enemies,"inventory_relic":state.relic,"save_roundtrip":save_ok,"physical_gate_locked_and_unlocked":test_gate_blocked and test_gate_open,"optional_face_track_loaded":not FileAccess.file_exists("res://assets/face-track.json") or (not guide_face.track.is_empty() and guide_face.track_applied),"optional_imported_morph_rig":not FileAccess.file_exists("res://assets/character.glb") or (not guide_face.procedural and not guide_face.rig_meshes.is_empty())}
	var passed:bool=true
	for c in checks.values():passed=passed and bool(c)
	var result={"schema":"genesis.engine-playtest.v1","passed":passed,"reason":reason,"checks":checks,"ticks":test_ticks,"health_min":test_min_health,"attack_count":test_attack_count,"stage":state.stage,"engine":"Godot physics runtime"}
	if not test_report.is_empty():
		var f=FileAccess.open(test_report,FileAccess.WRITE)
		if f!=null:f.store_string(JSON.stringify(result, "  "));f.close()
	print("GENESIS_PLAYTEST_RESULT ",JSON.stringify(result));get_tree().quit(0 if passed else 1)
