# Turtle excerpt and type table for the supplement; the excerpt is parsed back and checked against the graph
import sys,json,gzip,collections
sys.path[:0]=['/home/user/qmof-rec/audit/graph']
import build_graph as b
from rdflib import Graph,RDF,URIRef,Literal
R='/home/user/qmof-rec/audit/results/'
E=Graph().parse(R+'pilot_evidence_graph.ttl');E.parse(R+'pilot_verification_results.ttl')
B=str(b.QA);run='q3_lightweight_storage%7Cseed50%7CParetoCrowding';m='qmof-01be70a'
PX=[('obs',f'{B}obs/{m}/'),('tx',f'{B}tx/{run}/{m}/'),('score',f'{B}score/{run}/{m}/'),('run',f'{B}run/'),('mat',f'{B}material/'),('agent',f'{B}agent/'),('src',f'{B}source/'),('claim',f'{B}claim/pilot%2F'),('check',f'{B}verification/pilot%2F'),
('qa',B),('prov','http://www.w3.org/ns/prov#')]
def n(x):
    if x==RDF.type: return 'a'
    if isinstance(x,Literal):
        return json.dumps(str(x),ensure_ascii=False) if x.datatype is None else (str(x) if str(x) in('true','false') else f'"{x}"^^xsd:{str(x.datatype).split("#")[1]}')
    for p,u in PX:
        if str(x).startswith(u):
            r=str(x)[len(u):]
            if p=='src': return '<'+'SRC'+'>'
            if '/' in r and p=='check': r=r.replace('/','\\/')
            if '/' not in r.replace('\\/',''): return f'{p}:{r}'
    raise SystemExit(x)
S=[f'{B}obs/{m}/band_gap',f'{B}tx/{run}/{m}/band_gap',f'{B}score/{run}/{m}/band_gap',f'{B}score/{run}/{m}/stability',f'{B}verification/pilot%2FMISS-03/provaudit-verifier%2F0.1']
L=[f'@prefix {p}: <{u}> .' for p,u in PX if p not in('src','agent','mat','claim','run')]+[f'@prefix {p}: <{u}> .' for p,u in PX if p in('agent','mat','claim','run')]+['@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .']
for s in map(URIRef,S):
    d=collections.defaultdict(list)
    for p,o in E.predicate_objects(s): d[n(p)].append(n(o))
    L+=['',n(s)+' a '+d.pop('a')[0]+' ;']+[f'    {p} '+(' ,\n        '.join(sorted(o)))+' ;' for p,o in sorted(d.items())];L[-1]=L[-1][:-1]+'.'
src=str(E.value(URIRef(S[0]),b.PROV.wasDerivedFrom));txt='\n'.join(L)
G=Graph().parse(data=txt.replace('<SRC>',f'<{src}>'),format='turtle')
want=sum(len(list(E.predicate_objects(URIRef(s)))) for s in S)
assert len(G)==want and all(t in E for t in G),(len(G),want)
txt=txt.replace('<SRC>','src:'+src.split('/')[-1]).replace('@prefix xsd',f'@prefix src: <{B}source/> .\n@prefix xsd');G=Graph().parse(data=txt,format='turtle');assert len(G)==want and all(t in E for t in G)
r=[x for x in map(json.loads,gzip.open('/home/user/pkg4/provaudit-reproducibility/data/traces.jsonl.gz','rt')) if x['run_id']==run.replace('%7C','|')]
g=b.build_graph(r);loc=lambda x:str(x).split('#')[-1].split('/')[-1]
json.dump(dict(ttl=txt,n=want,triples=len(g),types=collections.Counter(loc(o) for o in g.objects(None,RDF.type)),preds=collections.Counter(loc(p) for p in g.predicates())),open('/home/user/an/kg.json','w'),indent=1)
print(txt,want,len(g))
