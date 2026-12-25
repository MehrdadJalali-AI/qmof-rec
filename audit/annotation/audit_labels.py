"""Check the facts behind the 80 labels in the metadata, CIF files and traces, without graph or verifier.

    python3 audit/annotation/audit_labels.py TRACES.jsonl
"""
import json,sys,collections as C
from pathlib import Path
R=str(Path(__file__).resolve().parents[2])+"/";sys.path[:0]=[R+'audit/verifier',R+'audit/graph',R+'audit/annotation']
from evidence import load_metadata,finite,cif_density,CIF_DIR
M=load_metadata();T=C.defaultdict(dict);S=C.defaultdict(dict);G=C.defaultdict(set)
for l in open(sys.argv[1]):
    r=json.loads(l);T[r['run_id'],r['qmof_id']][r['property']]=r;S[r['run_id']][r['rank']]=r['qmof_id']
    if r['property']=='band_gap':G[r['qmof_id']].add(r['raw_value'])
d=lambda q:finite(M['qmof-'+q]['density']);g=lambda q:finite(M['qmof-'+q]['band_gap']);cd=lambda q:cif_density(CIF_DIR/f'qmof-{q}.cif')
def t(q,run,p): return T[run,'qmof-'+q][p]
q3=lambda s,m:f'q3_lightweight_storage|seed{s}|{m}'
A='q1_co2_adsorption|seed42|LEA';near=lambda a,b,r=.005:abs(a-b)<=r*abs(b)
sl=lambda run:[x[5:] for _,x in sorted(S[run].items())]
q4='q4_balanced_discovery|seed48|Random';q5='q5_insulating_frameworks|seed44|SemanticOnly'
F={
'MISS-01':lambda:(x:=t('01be70a',q3(50,'ParetoCrowding'),'band_gap'))['raw_value'] is None and x['output_score']==0 and bool(x['fallback_policy']),
'MISS-02':lambda:g('01be70a') is None,'MISS-03':lambda:g('01be70a') is None,
'MISS-04':lambda:g('08a8daa') is None and '0.0' in t('08a8daa',q3(48,'Random'),'proxy_a')['fallback_policy'],
'MISS-05':lambda:t('08a8daa',q3(48,'Random'),'band_gap')['used_in_ranking'] is False,
'MISS-06':lambda:d('0bbddb3') is not None and not t('0bbddb3',q3(48,'Random'),'proxy_s')['fallback_policy'],
'MISS-07':lambda:near(3.309,g('13a76dd')) and t('13a76dd',A,'band_gap')['used_in_ranking'],
'MISS-08':lambda:t('13a76dd',A,'void_fraction')['used_in_ranking'] is False,
'EVID-01':lambda:near(.983,d('13a76dd')) and t('13a76dd',A,'density')['evidence_type']=='computed',
'EVID-02':lambda:t('13a76dd',A,'stability')['evidence_type']=='heuristic_proxy','EVID-03':lambda:t('235f291',A,'stability')['output_score']==t('235f291',A,'density')['output_score'],
'EVID-04':lambda:t('235f291',A,'band_gap')['evidence_type']=='computed' and near(3.336,g('235f291')),'EVID-05':lambda:'hse06' in t('235f291',A,'band_gap')['evidence_source'],
'EVID-06':lambda:'metadata_proxy' in t('ac6a77a',A,'proxy_s')['transformation'],'EVID-07':lambda:not near(2.0,g('a1a5849')),'EVID-08':lambda:'token' in t('cef46c3',A,'semantic_relevance')['transformation'],
'NUME-01':lambda:d('ac6a77a')<d('13a76dd'),'NUME-02':lambda:d('ac6a77a')<d('13a76dd'),'NUME-03':lambda:near(.983,d('13a76dd')),'NUME-04':lambda:near(.983,d('13a76dd')),
'NUME-05':lambda:g('4050181')-g('13a76dd')>1,'NUME-06':lambda:min(sl(q3(42,'LEA')),key=d)=='ac6a77a','NUME-07':lambda:min(sl(q3(42,'LEA')),key=d)!='13a76dd','NUME-08':lambda:g('01be70a') is None,
**{f'RECO-0{i}':(lambda q=q:near(cd(q),d(q),.01)) for i,q in ((1,'13a76dd'),(2,'4050181'),(3,'175a5d9'),(4,'b1cbe7a'))},
'RECO-05':lambda:near(.925,d('a1a5849')) and near(.686,d('b1cbe7a')) and M['qmof-a1a5849']['formula']==M['qmof-b1cbe7a']['formula'],
'RECO-06':lambda:not near(d('a1a5849'),d('b1cbe7a')),'RECO-07':lambda:not any('pbe' in k.lower() for k in M['qmof-235f291']),'RECO-08':lambda:len(G['qmof-235f291'])==1,
'UNSU-02':lambda:near(.829,d('ac6a77a')),'UNSU-03':lambda:sl(A)[0]=='13a76dd','UNSU-05':lambda:near(2.464,g('c0f392b')) and 1<=g('c0f392b')<=3.5,'UNSU-07':lambda:finite(M['qmof-13a76dd']['void_fraction']) is None,
'HO-MISS-01':lambda:g('f55a288') is None and t('f55a288',q3(50,'SemanticOnly'),'band_gap')['output_score']==0,'HO-MISS-02':lambda:g('a758683') is None,'HO-MISS-03':lambda:g('fcdce3e') is None,
'HO-MISS-04':lambda:not t('fb15c25',q3(46,'SemanticOnly'),'band_gap')['used_in_ranking'],'HO-MISS-05':lambda:'0.0' in t('f55a288',q3(50,'SemanticOnly'),'proxy_a')['fallback_policy'],
'HO-MISS-06':lambda:near(1.507,g('fbc9303')) and t('fbc9303','q4_balanced_discovery|seed42|SemanticOnly','band_gap')['used_in_ranking'],'HO-MISS-07':lambda:not t('ff6a634',q5,'void_fraction')['used_in_ranking'],'HO-MISS-08':lambda:d('ff6a634') is not None,
'HO-EVID-01':lambda:near(1.746,d('f58baa7')),'HO-EVID-02':lambda:t('9324158',q4,'band_gap')['evidence_type']=='computed' and g('9324158') is not None,'HO-EVID-03':lambda:g('f839aa6') is not None,
'HO-EVID-04':lambda:t('2fd988a','q5_insulating_frameworks|seed49|Random','stability')['evidence_type']=='heuristic_proxy','HO-EVID-05':lambda:t('b0aae08','q2_photocatalysis|seed42|Random','stability')['evidence_type']=='heuristic_proxy',
'HO-EVID-06':lambda:'metadata_proxy' in t('fcef258','q2_photocatalysis|seed51|SemanticOnly','proxy_a')['transformation'],'HO-EVID-07':lambda:'token' in t('f58baa7',q5,'semantic_relevance')['transformation'],'HO-EVID-08':lambda:not near(3.5,g('9324158')),
'HO-NUME-01':lambda:d('f6329bc')<d('e2ab328'),'HO-NUME-02':lambda:d('f6329bc')<d('e2ab328'),'HO-NUME-03':lambda:g('fd5d0f6')>g('f6f5670'),'HO-NUME-04':lambda:near(1.591,d('6d11fd4'),.02),'HO-NUME-05':lambda:near(1.591,d('6d11fd4')),
'HO-NUME-06':lambda:min(sl(q4),key=g)=='96efc84','HO-NUME-07':lambda:max(sl(q4),key=d)!='9324158','HO-NUME-08':lambda:g('a758683') is None,
**{f'HO-RECO-0{i}':(lambda q=q:near(cd(q),d(q),.01)) for i,q in ((1,'f9c2a3d'),(2,'f5de41a'),(3,'fa69f14'))},
'HO-RECO-04':lambda:not near(g('aa7ff00'),g('5c2c834')) or not near(d('aa7ff00'),d('5c2c834')),'HO-RECO-05':lambda:near(3.34,g('aa7ff00')) and near(3.63,g('5c2c834')),'HO-RECO-06':lambda:len(G['qmof-fbc9303'])==1 and ('q1_co2_adsorption|seed42|SemanticOnly','qmof-fbc9303') in T,
'HO-RECO-07':lambda:not any('pbe' in k.lower() for k in M['qmof-f839aa6']),'HO-RECO-08':lambda:sl(q4)[0]=='9324158','HO-UNSU-04':lambda:finite(M['qmof-6b9f186']['void_fraction']) is None,'HO-UNSU-08':lambda:near(1.63,g('ed02e1b')) and 1<=g('ed02e1b')<=3.5}
FIELDS='no such field: '+', '.join(M['qmof-13a76dd'])
ids=[json.loads(l)['case_id'] for f in ('pilot/pilot_cases','heldout/heldout_cases') for l in open(R+f'audit/{f}.jsonl')]
ok=[k for k in ids if k in F and F[k]()];bad=[k for k in ids if k in F and k not in ok];none=[k for k in ids if k not in F]
print(len(ok),'facts confirmed; failed',bad,'\nno recorded field at all',none,'|',FIELDS)
