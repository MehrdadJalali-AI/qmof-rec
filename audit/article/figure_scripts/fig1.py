import matplotlib;matplotlib.use('pdf')
import matplotlib.pyplot as plt,numpy as np
from matplotlib.path import Path
from matplotlib.patches import PathPatch,Circle,FancyBboxPatch
from PIL import Image
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Liberation Sans','Arial'],'pdf.fonttype':42})
C,Hh,M,INK,SUB,RUL='#2b5f94','#dd8f2f','#9aa1a9','#1b1f24','#5c646d','#d9dde1'
SUP,CON,INS='#2a8c7f','#bf4a3f','#6b737c'
W,H=160,113;f=plt.figure(figsize=(6.3,6.3*H/W));ax=f.add_axes([0,0,1,1]);ax.set_xlim(0,W);ax.set_ylim(H,0);ax.axis('off')
def t(x,y,s,fs=6.2,c=INK,w='normal',ha='left',va='center',**k): return ax.text(x,y,s,fontsize=fs,color=c,fontweight=w,ha=ha,va=va,**k)
def head(x,y,l,s): t(x,y,l,9,w='bold');t(x+4.4,y+.1,s,7,w='bold')
def bez(p,q,c,lw,ls='-',z=1,a=1):
    d=(q[0]-p[0])*.5;ax.add_patch(PathPatch(Path([p,(p[0]+d,p[1]),(q[0]-d,q[1]),q],[1,4,4,4]),fc='none',ec=c,lw=lw,ls=ls,zorder=z,alpha=a,capstyle='butt'))
def dot(x,y,r,k,z=3):
    if k=='miss': ax.add_patch(Circle((x,y),r,fc='white',ec=M,lw=1,ls=(0,(2,1.4)),zorder=z))
    else: ax.add_patch(Circle((x,y),r,fc=k,ec='white',lw=.8,zorder=z))
# ---- a
head(1,4,'a','Recommendation')
im=Image.open('/tmp/mof_fig.png');bg=Image.new('RGBA',im.size,'#f5f7f9');bg.alpha_composite(im);w=im.size[0];im=bg.convert('RGB').crop((0,int(w*.09),w,int(w*.91))).resize((1100,902),Image.LANCZOS)
g=ax.imshow(np.asarray(im),extent=(1,43,42.4,8),zorder=1,interpolation='none');cp=FancyBboxPatch((1,8),42,34.4,boxstyle='round,pad=0,rounding_size=1.6',fc='none',ec='none',transform=ax.transData);ax.add_patch(cp);g.set_clip_path(cp)
ax.set_xlim(0,W);ax.set_ylim(H,0);ax.set_aspect('auto')
t(1,46,'qmof-01be70a',6.8,w='bold');t(43,46,'rank 2 of 5, storage query',6.2,SUB,ha='right')
t(43,49.8,'Score',5.6,SUB,ha='right');t(1,49.8,'What the user sees',5.6,SUB)
for i,(n,v,s) in enumerate((('Band gap','','0.0'),('Density','0.392 g/cm³','1.0'),('Stability','','1.0'),('Relevance','','0.73'))):
    y=53.6+i*3.9;ax.plot([1,43],[y-2,y-2],color=RUL,lw=.5);t(1,y,n);t(31,y,v,ha='right');t(43,y,s,ha='right')
ax.plot([1,43],[67.2,67.2],color=RUL,lw=.5)
# ---- b
x0=50;head(x0,4,'b','Provenance record')
XI,XR,XS,XU=x0+29,x0+52,x0+85,x0+103
for x,s,ha in ((XI,'Input',"center"),(XR+8,'Rule',"center"),(XS,'Score',"center"),(XU,'Utility',"center")): t(x,10,s,5.8,SUB,ha=ha)
Y=dict(rel=17,den=28.5,sta=39.5,gap=50.5,voi=60)
U=(XU,29.5)
lab=dict(rel=('Query and metadata',''),den=('Density','0.392 g/cm³, calculated'),sta=('Stability','no value exists'),gap=('Band gap (HSE06)','missing'),voi=('Void fraction','missing'))
kind=dict(rel=C,den=C,sta='miss',gap='miss',voi='miss')
rule=dict(rel='token overlap\nand query rules',den='density bin\nbelow 1.0 scores 1.0',sta='copy of the\ndensity score',gap='fallback\nset to 0.0, then masked')
sc=dict(rel=('0.73',Hh,.389),den=('1.0',C,.389),sta=('1.0',Hh,.222),gap=('0.0',None,0))
for k,y in Y.items():
    a,b=lab[k]
    if b: t(XI-4,y-1.4,a,6.4,ha='right',w='bold');t(XI-4,y+1.6,b,5.8,SUB,ha='right')
    else: t(XI-4,y,a,6.4,ha='right',w='bold')
    if k!='rel': dot(XI,y,2,kind[k])
    else: dot(XI,y,2,'#c3cad1')
    if k=='voi': t(XR-6,y,'excluded from the ranking',5.8,SUB);continue
    s,c,w=sc[k];src=(XI,Y['den'] if k=='sta' else y);cc=M if k=='gap' else c
    bez((src[0]+2,src[1]),(XR-6,y),cc,1.1,(0,(2.4,1.6)) if k=='gap' else '-')
    ax.add_patch(FancyBboxPatch((XR-6,y-3.6),28,7.2,boxstyle='round,pad=0,rounding_size=1.2',fc='white',ec=cc,lw=.8,zorder=3,ls=(0,(2.4,1.6)) if k=='gap' else '-'))
    t(XR+8,y,rule[k],5.8,ha='center',zorder=4,linespacing=1.15)
    ax.plot([XR+22,XS-3],[y,y],color=cc,lw=1.1,ls=(0,(2.4,1.6)) if k=='gap' else '-',zorder=1)
    if k=='gap':
        dot(XS,y,3,'miss');t(XS,y,s,6.2,SUB,ha='center',zorder=5)
        t(XS+5,y-1.4,'masked',6,SUB);t(XS+5,y+1.6,'weight 0%',5.8,SUB)
    else:
        dot(XS,y,3,c);t(XS,y,s,6.2,'white','bold',ha='center',zorder=5)
        bez((XS+2.6,y),(U[0]-4.6,U[1]+dict(rel=-2.1,den=0,sta=2.1)[k]),c,w*14,a=.38);t(XS+5.2,y+dict(rel=-1.2,den=3.3,sta=3.6)[k],f'{w*100:.0f}%',5.8,SUB)
ax.add_patch(Circle(U,4.9,fc=INK,ec='none',zorder=4));t(*U,'0.894',6.6,'white','bold',ha='center',zorder=5)
# key
for x,k,s in ((x0,C,'calculated'),(x0+20,Hh,'heuristic proxy'),(x0+46,'miss','missing')): dot(x+1.5,67.2,1.25,k);t(x+4,67.2,s,5.8,SUB)
t(W-1,67.2,'Ribbon width: share of the utility weight',5.8,SUB,ha='right')
# ---- c
y0=74;head(1,y0,'c','Verification of claims against the record')
XA,XB,XC,XD=1,58,94,136
for x,s in ((XA,'Claim in an explanation'),(XB,'Claim frame'),(XC,'Evidence found'),(XD,'Verdict')): t(x,y0+6,s,5.8,SUB)
R=[('“The band-gap score was set to 0.0 because\nthe band gap was unavailable.”','score_fallback','band_gap, value 0.0','Input missing, fallback recorded',['miss'],'Supported',SUP,'ok'),
('“The ranking used an observed\nband gap.”','used_observed','band_gap','Input missing, score masked',['miss'],'Contradicted',CON,'no'),
('“The material has a calculated band gap\nof 0 eV.”','value','band_gap, 0 eV','No value; 0.0 is a fallback score',['miss'],'Insufficient\nevidence',INS,'q')]
for i,(q,k,a,e,_,v,c,ic) in enumerate(R):
    y=y0+13.6+i*10.2;ax.plot([1,W-1],[y-5.1,y-5.1],color=RUL,lw=.5)
    t(XA,y,q,6.3,linespacing=1.25);t(XB,y-1.5,k,6,family='Liberation Mono');t(XB,y+1.6,a,5.8,SUB,family='Liberation Mono')
    dot(XC+1.4,y,1.4,'miss');t(XC+4.4,y,e,6)
    ax.add_patch(Circle((XD+2.2,y),2.2,fc=c,ec='none',zorder=3));z=dict(color='white',lw=1.1,zorder=4,solid_capstyle='round',solid_joinstyle='round');X=XD+2.2
    if ic=='ok': ax.plot([X-1,X-.25,X+1.1],[y+.05,y+.85,y-.85],**z)
    elif ic=='no':
        for s in (1,-1): ax.plot([X-.75,X+.75],[y-.75*s,y+.75*s],**z)
    else: ax.plot([X-1,X+1],[y,y],**z)
    t(XD+6,y,v,6.4,c,'bold',linespacing=1.15)
for o in ('/home/user/v4/figures/fig1_workflow.pdf','/tmp/f1.pdf'): f.savefig(o,dpi=600)
f.savefig('/tmp/f1.png',dpi=300)
