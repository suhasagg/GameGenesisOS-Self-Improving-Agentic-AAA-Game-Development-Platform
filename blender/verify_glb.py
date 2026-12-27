"""Verify a generated GLB contains skin and actual nonzero morph deltas."""
import json, struct, sys
from pathlib import Path
p=Path(sys.argv[1]);data=p.read_bytes(); magic,v,total=struct.unpack_from('<4sII',data);assert magic==b'glTF' and v==2 and total==len(data)
n,kind=struct.unpack_from('<I4s',data,12);assert kind==b'JSON'; doc=json.loads(data[20:20+n]); morphs=sum(len(pr.get('targets',[])) for m in doc['meshes'] for pr in m['primitives']);assert morphs>0 and doc.get('skins'), (morphs,doc.get('skins'))
positions=[doc['accessors'][target['POSITION']] for mesh in doc['meshes'] for prim in mesh['primitives'] for target in prim.get('targets',[]) if 'POSITION' in target]
assert any(any(abs(v)>1e-6 for v in a.get('min',[])+a.get('max',[])) for a in positions), 'No nonzero facial morph deltas'
print(json.dumps({'morph_targets':morphs,'skins':len(doc['skins']),'animations':len(doc.get('animations',[])),'meshes':len(doc['meshes'])},indent=2))
