extends RefCounted
## Quest/inventory/save state. Progression is monotonic and validates save data.
var stage: int = 0
var hp: int = 100
var kits: int = 1
var relic: bool = false
var dead: bool = false
var defeated: Array[String] = []
var max_hp: int = 100
var total_enemies: int = 2
var expected_ids: Array[String] = []

func initialize(config: Dictionary) -> void:
	max_hp = int(config.player.max_hp)
	hp = max_hp
	total_enemies = config.enemies.size()
	expected_ids.clear()
	for enemy in config.enemies:
		expected_ids.append(str(enemy.id))

func interact(target: String) -> bool:
	if dead or stage >= 5:
		return false
	if stage == 0 and target == "beacon": stage = 1
	elif stage == 1 and target == "guide": stage = 2
	elif stage == 3 and target == "relic":
		relic = true
		stage = 4
	elif stage == 4 and target == "extract" and relic: stage = 5
	else: return false
	return true

func defeat(id: String) -> bool:
	if dead or stage != 2 or id not in expected_ids or id in defeated:
		return false
	defeated.append(id)
	if defeated.size() == total_enemies: stage = 3
	return true

func damage(amount: int) -> void:
	if dead or stage == 5:return
	hp = clampi(hp - maxi(amount, 0), 0, max_hp)
	dead = hp == 0

func heal(amount:int) -> bool:
	if dead or hp >= max_hp or kits <= 0:return false
	kits -= 1
	hp = mini(max_hp,hp+maxi(amount,0))
	return true

func snapshot(seed: int, position: Vector3) -> Dictionary:
	return {"schema":"genesis.save.v1","seed":seed,"stage":stage,"hp":hp,"kits":kits,"relic":relic,"defeated":defeated.duplicate(),"position":[position.x,position.y,position.z]}

func restore(data: Dictionary, seed: int) -> bool:
	if data.get("schema") != "genesis.save.v1" or data.get("seed") != seed:return false
	for k in ["stage","hp","kits"]:
		if not data.has(k) or not (data[k] is int or data[k] is float) or not is_finite(float(data[k])) or float(data[k]) != floor(float(data[k])):return false
	if not data.get("relic") is bool or not data.get("defeated") is Array or not data.get("position") is Array:return false
	var s: int=int(data.stage)
	var h: int=int(data.hp)
	var k: int=int(data.kits)
	if s<0 or s>5 or h<1 or h>max_hp or k<0 or k>1 or data.position.size()!=3:return false
	var ids: Array[String]=[]
	for item in data.defeated:
		if not item is String or item not in expected_ids or item in ids:return false
		ids.append(item)
	if (s<2 and not ids.is_empty()) or (s==2 and ids.size()==total_enemies) or (s>=3 and ids.size()!=total_enemies) or bool(data.relic)!=(s>=4):return false
	for v in data.position:
		if not (v is float or v is int) or not is_finite(float(v)):return false
	if absf(float(data.position[0]))>9.5 or float(data.position[1])<.5 or float(data.position[1])>5.0 or float(data.position[2]) < -73 or float(data.position[2]) > 12:return false
	stage=s;hp=h;kits=k;relic=data.relic;defeated=ids;dead=false
	return true
