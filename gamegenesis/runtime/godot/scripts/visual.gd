extends RefCounted
## Shared procedural geometry and animated facial proxy.
static func material(color: Color, metallic: float = 0.0, glow: float = 0.0) -> StandardMaterial3D:
	var m=StandardMaterial3D.new()
	m.albedo_color=color;m.metallic=metallic;m.roughness=.74
	if glow>0:
		m.emission_enabled=true;m.emission=color;m.emission_energy_multiplier=glow
	return m

static func box(parent:Node3D, center:Vector3, size:Vector3, mat:Material, solid:bool=false) -> Node3D:
	var root:Node3D
	if solid:
		var body=StaticBody3D.new();root=body
		var c=CollisionShape3D.new();var s=BoxShape3D.new();s.size=size;c.shape=s;body.add_child(c)
	else:root=Node3D.new()
	parent.add_child(root);root.position=center
	var mesh=MeshInstance3D.new();var b=BoxMesh.new();b.size=size;mesh.mesh=b;mesh.material_override=mat;root.add_child(mesh)
	return root

static func sphere(parent:Node3D,center:Vector3,scale:Vector3,mat:Material)->MeshInstance3D:
	var n=MeshInstance3D.new();var s=SphereMesh.new();s.radius=.5;s.height=1;s.radial_segments=16;s.rings=8;n.mesh=s;n.material_override=mat;parent.add_child(n);n.position=center;n.scale=scale;return n

static func cylinder(parent:Node3D,center:Vector3,radius:float,height:float,mat:Material)->MeshInstance3D:
	var n=MeshInstance3D.new();var s=CylinderMesh.new();s.top_radius=radius*.75;s.bottom_radius=radius;s.height=height;s.radial_segments=12;n.mesh=s;n.material_override=mat;parent.add_child(n);n.position=center;return n
