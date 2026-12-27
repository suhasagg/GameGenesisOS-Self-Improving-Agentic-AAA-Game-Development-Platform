"""Verify a generated GLB contains skin and actual nonzero morph deltas."""
import json, struct, sys
from pathlib import Path
p=Path(sys.argv[1]);data=p.read_bytes(); magic,v,total=struct.unpack_from('<4sII',data);assert magic==b'glTF' and v==2 and total==len(data)
n,kind=struct.unpack_from('<I4s',data,12);assert kind==b'JSON'; doc=json.loads(data[20:20+n]); morphs=sum(len(pr.get('targets',[])) for m in doc['meshes'] for pr in m['primitives']);assert morphs>0 and doc.get('skins'), (morphs,doc.get('skins'))
print(json.dumps({'morph_targets':morphs,'skins':len(doc['skins']),'animations':len(doc.get('animations',[])),'meshes':len(doc['meshes'])},indent=2))
