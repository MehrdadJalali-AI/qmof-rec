# Overview figure: the recommendation pipeline (earlier work) and ProvAudit (this paper)
import matplotlib;matplotlib.use('pdf')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle,FancyBboxPatch,Polygon
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Liberation Sans','Arial'],'pdf.fonttype':42})
C,Hh,M,INK,SUB,RUL='#2b5f94','#dd8f2f','#9aa1a9','#1b1f24','#5c646d','#d9dde1'
SUP,CON,INS='#2a8c7f','#bf4a3f','#6b737c';G='#c3cad1'
W,H=160,103;f=plt.figure(figsize=(6.3,6.3*H/W));ax=f.add_axes([0,0,1,1]);ax.set_xlim(0,W);ax.set_ylim(H,0);ax.axis('off')
def t(x,y,s,fs=6.2,c=INK,w='normal',ha='left',va='center',**k): return ax.text(x,y,s,fontsize=fs,color=c,fontweight=w,ha=ha,va=va,**k)
def rr(x,y,w,h,fc,ec='none',lw=.8,r=1.6,z=2,**k): ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle=f'round,pad=0,rounding_size={r}',fc=fc,ec=ec,lw=lw,zorder=z,**k))
def ln(x,y,c=INK,lw=1,z=5,**k): ax.plot(x,y,color=c,lw=lw,zorder=z,solid_capstyle='round',**k)
def dot(x,y,r,c,z=6): ax.add_patch(Circle((x,y),r,fc=c,ec='white',lw=.5,zorder=z))
def miss(x,y,r,z=6): ax.add_patch(Circle((x,y),r,fc='white',ec=M,lw=.8,ls=(0,(1.8,1.2)),zorder=z))
def arr(p,q,c=INK,lw=1.1,z=4):
    import math
    a=math.atan2(q[1]-p[1],q[0]-p[0]);u,v=math.cos(a),math.sin(a);b=(q[0]-1.9*u,q[1]-1.9*v)
    ax.plot([p[0],b[0]],[p[1],b[1]],color=c,lw=lw,zorder=z,solid_capstyle='butt')
    ax.add_patch(Polygon([q,(b[0]-1.15*v,b[1]+1.15*u),(b[0]+1.15*v,b[1]-1.15*u)],fc=c,ec='none',zorder=z))
def swap(x,y):
    for s in (1,-1): arr((x-1.7*s,y-.75*s),(x+1.9*s,y-.75*s),SUB,.7,7) if 0 else (ax.plot([x-1.6*s,x+.9*s],[y-.8*s]*2,color=SUB,lw=.8,zorder=7),ax.add_patch(Polygon([(x+1.9*s,y-.8*s),(x+.7*s,y-1.5*s),(x+.7*s,y-.1*s)],fc=SUB,ec='none',zorder=7)))
BW=30;X=[4,45,86,127];cx=[x+BW/2 for x in X]
# ---- pipeline
t(4,4,'Recommendation pipeline',7.2,w='bold');t(156,4,'Earlier work and existing tools',6.2,SUB,ha='right')
Y,BH=8.5,28
def sysbox(i,name,case,case2,sw=True):
    rr(X[i],Y,BW,BH,'white',M,.8)
    t(cx[i],Y+15.6,name,6.8,w='bold',ha='center');t(cx[i],Y+20,case,6.2,C if sw else SUB,'bold' if sw else 'normal',ha='center');t(cx[i],Y+23.7,case2,5.8,SUB,ha='center')
    if sw: swap(X[i]+BW-3.2,Y+2.7)
sysbox(0,'Materials data','QMOF','20,372 MOF records');sysbox(1,'Recommender','QMOF-Rec','published earlier')
sysbox(2,'Explanation','Template or LLM','why this material?');sysbox(3,'Researcher','selects candidates','for further study',False)
# glyphs, centred on y=Y+7.5
g=Y+7.6
for r in range(3):
    yy=g-3.6+r*3.6;ln([cx[0]-9,cx[0]-5],[yy,yy],G,2.2)
    for k in range(3): (miss if (r,k) in ((0,1),(1,2),(2,2)) else lambda a,b,c: dot(a,b,c,C))(cx[0]-2+k*3.6,yy,1.15)
for r,w in enumerate((13,10,7)):
    yy=g-3.6+r*3.6;t(cx[1]-8,yy,str(r+1),5.8,SUB,ha='center');ax.add_patch(plt.Rectangle((cx[1]-6,yy-1.1),w,2.2,fc=INK if r==0 else G,ec='none',zorder=5))
rr(cx[2]-8.5,g-5.4,17,8.8,'#eef1f4',r=1.4,z=3);ax.add_patch(Polygon([(cx[2]-5,g+3),(cx[2]-1.8,g+3),(cx[2]-5,g+5)],fc='#eef1f4',ec='none',zorder=3))
for r,w in enumerate((13,13,8)): ln([cx[2]-6.5,cx[2]-6.5+w],[g-3.4+r*2.4]*2,M,1.4)
ax.add_patch(Circle((cx[3],g-2.3),2.5,fc=INK,ec='none',zorder=5))
from matplotlib.patches import Wedge
ax.add_patch(Wedge((cx[3],g+5.4),4.9,180,360,fc=INK,ec='none',zorder=5))
for i in range(3): arr((X[i]+BW+.6,Y+BH/2),(X[i+1]-.6,Y+BH/2))
# ---- ProvAudit
P=47;PH=47;rr(1,P,158,PH,'#e9f0f7',r=2.4,z=1)
t(4,P+5.2,'ProvAudit',8.6,C,'bold');t(4,P+9.6,'This paper',6.2,SUB)
t(4,P+17.2,'General by design',6.2,w='bold');t(4,P+22.4,'trace states, graph\nconstraints, verdicts',6,SUB,linespacing=1.25)
t(4,P+31.4,'Written per application',6.2,w='bold');t(4,P+36.6,'trace points, claim\nkinds, rules',6,SUB,linespacing=1.25)
r1,r2,SH=P+4,P+26,17
def st(i,y,n,name,sub):
    rr(X[i],y,BW,SH,'white',C,1);dot(X[i]+3.6,y+3.7,2,C);t(X[i]+3.6,y+3.75,str(n),6,'white','bold',ha='center',zorder=8)
    t(X[i]+7,y+3.75,name,6.6,w='bold');t(cx[i],y+13.6,sub,5.8,SUB,ha='center')
st(1,r1,1,'Tracing','inputs, rules, fallbacks');st(1,r2,2,'Provenance graph','validated record')
st(2,r1,3,'Claim extraction','text to claim frames');st(2,r2,4,'Verification','fixed rules, cited evidence')
# stage glyphs
y=r1+8.9;x=cx[1]
dot(x-9,y,1.3,C);ln([x-7.4,x-3.4],[y,y],C,.9);rr(x-3.2,y-1.6,6.4,3.2,'white',C,.8,.6,5);ln([x+3.4,x+7.4],[y,y],C,.9);dot(x+9,y,1.3,C)
y=r2+8.8;N=[(-9,-.4),(-3,-1.6),(-3,1.7),(3.4,0),(9,-.4)]
for a,b in ((0,1),(0,2),(1,3),(2,3),(3,4)): ln([x+N[a][0],x+N[b][0]],[y+N[a][1],y+N[b][1]],C,.8,4)
for k,(a,b) in enumerate(N): (miss(x+a,y+b,1.2) if k==2 else dot(x+a,y+b,1.3,Hh if k==3 else C))
y=r1+8.9;x=cx[2]
ln([x-10,x-7],[y,y],G,1.6);ln([x-5.6,x-1],[y,y],C,2.2);arr((x+.8,y),(x+4,y),C,.9);t(x+7.8,y,'{ }',7,C,'bold',ha='center')
y=r2+8.7
ln([x-10,x-4],[y,y],C,2.2);t(x,y+.3,'=',8,SUB,ha='center');t(x,y-1.9,'?',5.4,SUB,ha='center')
for a,b in ((4,8),): ln([x+a,x+b],[y,y],C,.8,4)
dot(x+4,y,1.3,C);dot(x+8.6,y,1.3,Hh)
# verdicts
rr(X[3],r2-6,BW,SH+6,'white',C,1);t(cx[3],r2-2.8,'Verdict and evidence',6.4,w='bold',ha='center')
z=dict(color='white',lw=1,zorder=8,solid_capstyle='round',solid_joinstyle='round')
for k,(s,c) in enumerate((('Supported',SUP),('Contradicted',CON),('Insufficient\nevidence',INS))):
    a,b=X[3]+5,r2+2+k*5.1;ax.add_patch(Circle((a,b),1.9,fc=c,ec='none',zorder=6))
    if k==0: ax.plot([a-.85,a-.2,a+.95],[b+.05,b+.75,b-.75],**z)
    elif k==1:
        for q in (1,-1): ax.plot([a-.65,a+.65],[b-.65*q,b+.65*q],**z)
    else: ax.plot([a-.85,a+.85],[b,b],**z)
    t(a+3.8,b,s,6.4,c,'bold',linespacing=1.1)
# flows
arr((cx[1],Y+BH+.6),(cx[1],r1-.6),C,1.3);arr((cx[2],Y+BH+.6),(cx[2],r1-.6),C,1.3)
arr((cx[1],r1+SH+.4),(cx[1],r2-.5),C,1.3);arr((cx[2],r1+SH+.4),(cx[2],r2-.5),C,1.3)
arr((X[1]+BW+.5,r2+SH/2),(X[2]-.6,r2+SH/2),C,1.3);arr((X[2]+BW+.5,r2+SH/2),(X[3]-.6,r2+SH/2),C,1.3)
arr((cx[3],r2-6.5),(cx[3],Y+BH+.6),C,1.3)
yl=Y+BH+5
t(cx[1]+1.8,yl,'reads the run',5.8,SUB);t(cx[2]+1.8,yl,'reads the text',5.8,SUB);t(cx[3]-1.8,yl,'checked claims',5.8,SUB,ha='right')
# key
swap(6,98.6);t(9.6,98.6,'Exchangeable by design. Only the cases named in blue were tested in this paper.',5.8,SUB)
for o in ('/home/user/v4/figures/fig_overview.pdf',): f.savefig(o)
f.savefig('/tmp/ov.pdf')
