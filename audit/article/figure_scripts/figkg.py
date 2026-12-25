# Part of the real provenance graph of one recommendation. Every node value is read from the graph and
# every arrow is asserted to be a triple in it.
import matplotlib;matplotlib.use('pdf')
import matplotlib.pyplot as plt,math,sys
from matplotlib.patches import Circle,FancyBboxPatch,Polygon,Rectangle
from rdflib import Graph,Namespace,RDF
R='/home/user/qmof-rec/audit/results/'
g=Graph().parse(R+'pilot_evidence_graph.ttl');g.parse(R+'pilot_verification_results.ttl')
B='https://github.com/MehrdadJalali-AI/qmof-rec/audit#';QA=Namespace(B);PV=Namespace('http://www.w3.org/ns/prov#');QU=Namespace('http://qudt.org/schema/qudt/')
run='q3_lightweight_storage%7Cseed50%7CParetoCrowding';m='qmof-01be70a'
n=dict(run=QA['run/'+run],mat=QA['material/'+m],sel=QA[f'selection/{run}/2'],cl=QA['claim/pilot%2FMISS-03'])
for p in ('density','band_gap'): n['o_'+p]=QA[f'obs/{m}/{p}']
for p in ('density','band_gap','stability'): n['t_'+p]=QA[f'tx/{run}/{m}/{p}'];n['s_'+p]=QA[f'score/{run}/{m}/{p}']
n['src']=g.value(n['o_density'],PV.wasDerivedFrom);n['vr']=QA['verification/pilot%2FMISS-03/provaudit-verifier%2F0.1']
def v(k,p):
    x=g.value(n[k],p);assert x is not None,(k,p);x=str(x);return x.split('#')[-1] if x.startswith('http') else x
assert (QA[f'obs/{m}/stability'],None,None) not in g and (n['run'],PV.used,n['s_band_gap']) not in g
assert g.value(n['o_band_gap'],QA.hasValue) is None
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Liberation Sans','Arial'],'pdf.fonttype':42})
C,Hh,M,INK,SUB='#2b5f94','#c97a1c','#9aa1a9','#1b1f24','#5c646d';CON='#bf4a3f';D=(0,(2.4,1.6))
W,H=160,110;f=plt.figure(figsize=(6.3,6.3*H/W));ax=f.add_axes([0,0,1,1]);ax.set_xlim(0,W);ax.set_ylim(H,0);ax.axis('off')
def t(x,y,s,fs=5.6,c=INK,w='normal',ha='left',va='center',**k): return ax.text(x,y,s,fontsize=fs,color=c,fontweight=w,ha=ha,va=va,**k)
def node(x,y,w,h,ty,ti,at,ec=M,fc='white',act=False,ls='-'):
    ax.add_patch(Rectangle((x,y),w,h,fc=fc,ec=ec,lw=1,ls=ls,zorder=3) if act else FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=2',fc=fc,ec=ec,lw=1,ls=ls,zorder=3))
    t(x+2,y+2.6,ty,5.2,SUB,zorder=4);t(x+2,y+5.9,ti,6.6,INK,'bold',zorder=4)
    for i,a in enumerate(at): t(x+2,y+9.2+i*2.75,a,5.4,INK,zorder=4)
def edge(a,p,b,P,Q,lab=None,at=None,c=SUB,ha='center',ls='-'):
    assert (n[a],p,n[b]) in g,(a,p,b)
    k=math.atan2(Q[1]-P[1],Q[0]-P[0]);u,w=math.cos(k),math.sin(k);e=(Q[0]-1.7*u,Q[1]-1.7*w)
    ax.plot([P[0],e[0]],[P[1],e[1]],color=c,lw=.9,ls=ls,zorder=2);ax.add_patch(Polygon([Q,(e[0]-w,e[1]+u),(e[0]+w,e[1]-u)],fc=c,ec='none',zorder=2))
    if lab: t(*at,lab,5.2,c,ha=ha,zorder=5)
O,T,S,U=1,47,100,136;ow,tw,sw,uw=30,33.5,24,23
y1,y2,y3,h=26.5,45,63.5,14.6
q=g.value(n['o_density'],QA.hasValue);val=float(g.value(q,QU.numericValue));assert str(g.value(q,QU.unit)).endswith('GM-PER-CentiM3')
node(O,3,ow,13.2,'qa:Source','QMOF metadata',['sha256 '+v('src',QA.sha256)[:8]+'…'])
node(T,3,tw,13.2,'qa:Material',v('mat',QA.qmofId),[v('mat',QA.formula)])
node(U,3,uw,13.2,'qa:Selection','rank '+v('sel',QA.rank),[],INK)
node(O,y1,ow,h,'qa:PropertyObservation','density',[f'{val:.3f} g/cm³',v('o_density',QA.availability)+', '+v('o_density',QA.evidenceType)],C)
node(O,y3,ow,h,'qa:PropertyObservation','band_gap',['no value',v('o_band_gap',QA.availability)],M,ls=D)
t(O+ow/2,y2+h/2,'no stability observation\nexists in the graph',5.4,SUB,ha='center',style='italic',linespacing=1.2)
rl=lambda k:v(k,QA.rule).split(':')[0]
node(T,y1,tw,h,'qa:Transformation','density',[rl('t_density')],C,act=True)
node(T,y2,tw,h,'qa:Transformation','stability',[rl('t_stability'),'fallback: use density score' if v('t_stability',QA.fallbackPolicy)=='use_density_score' else 1/0],Hh,act=True)
node(T,y3,tw,h,'qa:Transformation','band_gap',[rl('t_band_gap'),'fallback: set to 0.0, then masked' if v('t_band_gap',QA.fallbackPolicy)=='score_set_to_0.0_then_masked' else 1/0],M,act=True,ls=D)
for p,y,c,ls in (('density',y1,C,'-'),('stability',y2,Hh,'-'),('band_gap',y3,M,D)):
    k='s_'+p;node(S,y,sw,h,'qa:Score',p+' '+str(float(v(k,QA.scoreValue))),[v(k,QA.evidenceType),'usedInRanking '+v(k,QA.usedInRanking)],c,ls=ls)
node(U,y1,uw,y2+h-y1,'qa:RecommendationRun','',[],INK,act=True)
t(U+2,y1+5.9,v('run',QA.method),6,INK,'bold',zorder=4)
t(U+2,y1+13.5,'query q3,\nlightweight storage' if v('run',QA.queryId)=='q3_lightweight_storage' else 1/0,5.4,zorder=4,linespacing=1.25);t(U+2,y1+18.6,'seed '+v('run',QA.seed),5.4,zorder=4)
# derivation
gx=(O+ow+T)/2;gs=(T+tw+S)/2;gu=(S+sw+U)/2
edge('o_density',PV.wasDerivedFrom,'src',(9,y1),(9,16.6),'prov:wasDerivedFrom',(10.4,21.6),ha='left')
edge('o_density',QA.ofMaterial,'mat',(O+ow-.6,y1+.6),(T-.4,12),'qa:ofMaterial',(37.5,14.6))
edge('sel',QA.ofMaterial,'mat',(U,9.6),(T+tw+.4,9.6),'qa:ofMaterial',(110,8))
edge('sel',PV.wasGeneratedBy,'run',(U+uw/2,16.2),(U+uw/2,y1-.4),'prov:wasGeneratedBy',(U+uw/2-1.4,21.6),ha='right')
edge('t_density',PV.used,'o_density',(T,y1+6.6),(O+ow+.4,y1+6.6),'prov:used',(gx,y1+5))
edge('t_stability',PV.used,'o_density',(T,y2+5),(O+ow+.4,y1+11.2),'prov:used',(39.6,y2+4.4),ha='right')
edge('t_band_gap',PV.used,'o_band_gap',(T,y3+4.6),(O+ow+.4,y3+4.6),'prov:used',(gx,y3+3))
edge('t_band_gap',QA.missingInput,'o_band_gap',(T,y3+8.8),(O+ow+.4,y3+8.8),'qa:missingInput',(gx,y3+10.6))
for p,y in (('density',y1),('stability',y2),('band_gap',y3)):
    edge('s_'+p,PV.wasGeneratedBy,'t_'+p,(S,y+6.6),(T+tw+.4,y+6.6),'prov:wasGeneratedBy',(gs,y+5))
    if p!='band_gap': edge('run',PV.used,'s_'+p,(U,y+6.6),(S+sw+.4,y+6.6),'prov:used',(gu,y+5))
t(U,y3+6.6,'not used by the run',5.4,SUB,style='italic')
# claim check
yc=90;ax.add_patch(FancyBboxPatch((.5,yc-2.6),159,19.6,boxstyle='round,pad=0,rounding_size=2.4',fc='#f8eeec',ec='none',zorder=0))
node(T,yc,tw,14.4,'qa:VerificationResult','',[],CON)
X=T+4;Y=yc+6.4;ax.add_patch(Circle((X,Y),1.9,fc=CON,ec='none',zorder=5))
for s in (1,-1): ax.plot([X-.65,X+.65],[Y-.65*s,Y+.65*s],color='white',lw=1,zorder=6,solid_capstyle='round')
t(X+3.2,Y,v('vr',QA.verdict),6.6,CON,'bold',zorder=5);t(T+2,yc+11.2,'rule '+v('vr',QA.ruleVersion).split('#')[-1],5.4,zorder=5)
txt=v('cl',QA.text);assert txt=='The ranking of qmof-01be70a used an observed band gap.'
node(S,yc,57,14.4,'qa:Claim','',[],CON)
t(S+2,yc+8,'“The ranking of qmof-01be70a\nused an observed band gap.”',6.2,zorder=5,linespacing=1.25)
t(4,yc+4.6,'Claim check',6.6,CON,'bold');t(4,yc+9.4,'The verdict cites the\nthree nodes it inspected',5.4,SUB,linespacing=1.2)
edge('vr',QA.verifies,'cl',(T+tw,yc+7.2),(S-.4,yc+7.2),'qa:verifies',(gs,yc+5.6),CON)
edge('vr',QA.inspected,'o_band_gap',(T+3,yc),(O+ow-4,y3+h+.4),None,c=CON)
edge('vr',QA.inspected,'t_band_gap',(T+tw/2,yc),(T+tw/2,y3+h+.4),'qa:inspected',(T+tw/2+1.4,84),CON,ha='left')
edge('vr',QA.inspected,'s_band_gap',(T+tw-3,yc),(S+4,y3+h+.4),None,c=CON)
assert len(list(g.objects(n['vr'],QA.inspected)))==3
f.savefig('/home/user/v4/figures/fig_graph.pdf');f.savefig('/tmp/kg.pdf')
