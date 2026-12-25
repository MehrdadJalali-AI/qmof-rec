ROLL=10
import numpy as np,re,sys
from PIL import Image
P='/home/user/qmof-rec/backend/data/relaxed_structures/qmof-01be70a.cif'
L=open(P).read().split('\n');g=lambda k:float(next(l for l in L if l.startswith(k)).split()[1])
a,b,c=[g(f'_cell_length_{x}') for x in 'abc'];al,be,ga=[np.radians(g(f'_cell_angle_{x}')) for x in ('alpha','beta','gamma')]
v3=np.array([np.cos(be),(np.cos(al)-np.cos(be)*np.cos(ga))/np.sin(ga),0]);v3[2]=np.sqrt(1-v3@v3)
M=np.array([[a,0,0],[b*np.cos(ga),b*np.sin(ga),0],c*v3])
A=[l.split() for l in L if re.match(r'^[A-Z][a-z]?\s+[A-Z][a-z]?\d+\s+\d',l)]
E=np.array([x[0] for x in A]);F=np.array([[float(y) for y in x[3:6]] for x in A])
R={'Zn':1.25,'C':.76,'N':.72,'F':.62}
S=np.array([[i,j,k] for i in range(-3,4) for j in range(-3,4) for k in range(-3,4)])
X=((F[None]+S[:,None]).reshape(-1,3))@M;EE=np.tile(E,len(S));RR=np.array([R[e] for e in EE])
# origin at a zinc atom near the block centre
z=X[EE=='Zn'];o=z[np.argmin(((z-X.mean(0))**2).sum(1))]
X=X-o;view=float(sys.argv[1]) if len(sys.argv)>1 else 0;RAD=float(sys.argv[2]) if len(sys.argv)>2 else 15
dn={0:M[0]+M[1],1:M[1]+M[2],2:M[0]+M[2]}[int(view)];dn=dn/np.linalg.norm(dn)
zz=X@dn;pr=((X-zz[:,None]*dn)**2).sum(1)**.5;k=(pr<RAD*1.45+3)&(np.abs(zz)<13);X,EE,RR=X[k],EE[k],RR[k]
D=np.sqrt(np.maximum(0,((X**2).sum(1)[:,None]+(X**2).sum(1)[None]-2*X@X.T)));bd=[(i,j) for i in range(len(X)) for j in range(i) if .5<D[i,j]<RR[i]+RR[j]+.35]
inn=np.ones(len(X),bool)
zn=X[EE=='Zn'];d=np.sort(((zn[:,None]-zn[None])**2).sum(2)**.5,axis=1);print('ang',len(X),len(bd),'Zn-Zn',d[:,1].min())
# orient along a cell axis with a small tilt
def rot(ax,t):
    ax=ax/np.linalg.norm(ax);K=np.array([[0,-ax[2],ax[1]],[ax[2],0,-ax[0]],[-ax[1],ax[0],0]]);return np.eye(3)+np.sin(t)*K+(1-np.cos(t))*K@K
n=dn;n=n/np.linalg.norm(n);ax=np.cross(n,[0,0,1]);Q=rot(ax,np.arccos(n[2])) if np.linalg.norm(ax)>1e-6 else np.eye(3)
X=X@Q.T@rot(np.array([0,0,1.]),np.radians(ROLL)).T@rot(np.array([1,.35,0.]),np.radians(float(sys.argv[3]) if len(sys.argv)>3 else 5)).T
COL_={'Zn':(47,93,140),'C':(118,124,132),'N':(122,170,214),'F':(176,206,190)}
COL={'Zn':(35,84,140),'C':(112,120,130),'N':(110,164,214),'F':(168,204,188)}
N=int(sys.argv[4]) if len(sys.argv)>4 else 700;sc=N/(2*RAD+3);H=np.zeros((N,N))-1e9;I=np.zeros((N,N,3));Al=np.zeros((N,N))
lt=np.array([-.45,.55,.75]);lt/=np.linalg.norm(lt)
def shade(nx,ny,nz,col,z):
    df=np.clip(nx*lt[0]+ny*lt[1]+nz*lt[2],0,1);sp=np.clip(2*df*nz-lt[2],0,1)**24
    s=(.48+.6*df)[...,None]*np.array(col)/255+.35*sp[...,None];f=np.clip((z+16)/32,0,1)[...,None];f=.25+.75*f
    return np.clip(s,0,1)*f+(1-f)*np.array([.95,.96,.97])
def put(x0,x1,y0,y1,fn):
    i0,i1=max(0,int((x0+RAD+1.5)*sc)),min(N,int((x1+RAD+1.5)*sc)+2);j0,j1=max(0,int((RAD+1.5-y1)*sc)),min(N,int((RAD+1.5-y0)*sc)+2)
    if i0>=i1 or j0>=j1:return
    px,py=np.meshgrid(np.arange(i0,i1)/sc-RAD-1.5,RAD+1.5-np.arange(j0,j1)/sc);m,z,rgb=fn(px,py);h=H[j0:j1,i0:i1];m&=z>h;h[m]=z[m];I[j0:j1,i0:i1][m]=rgb[m];Al[j0:j1,i0:i1][m]=1
def sph(p,r,col):
    def fn(x,y):
        q=r*r-(x-p[0])**2-(y-p[1])**2;m=q>0;w=np.sqrt(np.clip(q,0,None));z=p[2]+w;return m,z,shade((x-p[0])/r,(y-p[1])/r,w/r,col,z)
    put(p[0]-r,p[0]+r,p[1]-r,p[1]+r,fn)
def cyl(p,q,r,col):
    d=q-p;l=np.linalg.norm(d[:2])
    if l<1e-3:return
    u=d[:2]/l;s=d[2]/l
    def fn(x,y):
        t=(x-p[0])*u[0]+(y-p[1])*u[1];w=-(x-p[0])*u[1]+(y-p[1])*u[0];m=(np.abs(w)<r)&(t>0)&(t<l);h=np.sqrt(np.clip(r*r-w*w,0,None))
        c=1/np.sqrt(1+s*s);z=p[2]+t*s+h/c;return m,z,shade(-u[1]*w/r-u[0]*s*c*h/r,u[0]*w/r-u[1]*s*c*h/r,h/r*c,col,z)
    put(min(p[0],q[0])-r,max(p[0],q[0])+r,min(p[1],q[1])-r,max(p[1],q[1])+r,fn)
SZ={'Zn':.95,'C':.42,'N':.46,'F':.44}
con=set()
for i,j in bd:
    if inn[i] or inn[j]: con|={i,j}
    else: continue
    m=(X[i]+X[j])/2;cyl(X[i],m,.17,COL[EE[i]]);cyl(X[j],m,.17,COL[EE[j]])
for i in con: sph(X[i],SZ[EE[i]],COL[EE[i]])
im=Image.fromarray((np.dstack([I,Al])*255).astype('uint8'),'RGBA');im=im.resize((N//2,N//2),Image.LANCZOS)
im.save(f'/tmp/mof_{sys.argv[5] if len(sys.argv)>5 else int(view)}.png')
