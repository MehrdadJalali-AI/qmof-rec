import json,csv,sys,random,collections as C
import numpy as np, matplotlib; matplotlib.use('pdf')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Liberation Sans','Arial'],'pdf.fonttype':42,'font.size':7,'axes.linewidth':.6,'axes.spines.top':False,'axes.spines.right':False,'xtick.major.width':.6,'ytick.major.width':.6,'xtick.major.size':2.5,'ytick.major.size':2.5,'axes.titlesize':7.5,'axes.titleweight':'bold','axes.titlelocation':'left','legend.frameon':False,'legend.fontsize':6.3,'axes.edgecolor':'#555','axes.labelcolor':'#222','text.color':'#191919'})
B,O,A,Y='#2b5f94','#c8553d','#2a8c7f','#dd8f2f';LB,LY,MI='#7fb0dc','#f0c98a','#b4bac1'; G='#b9b9b2'; INK='#191919'
OUT='/home/user/v4/figures/'; W=6.3
def save(f,n): f.savefig(OUT+n+'.pdf',bbox_inches='tight',pad_inches=.03); f.savefig(f'/tmp/fig_{n}.png',dpi=170,bbox_inches='tight',pad_inches=.03); plt.close(f)
def let(ax,l,dx=-.02,dy=1.06): ax.text(dx,dy,l,transform=ax.transAxes,fontsize=9,fontweight='bold',ha='right',va='bottom')
QN={'q1_co2_adsorption':'CO$_2$ adsorption','q2_photocatalysis':'Photocatalysis','q3_lightweight_storage':'Lightweight storage','q4_balanced_discovery':'Balanced discovery','q5_insulating_frameworks':'Insulating frameworks'}

def anatomy():
    d=json.load(open('/home/user/an/anatomy.json'));Q=list(QN);miss=np.array([g is None for g in d['gap']])
    f,ax=plt.subplots(2,2,figsize=(W,4.6),gridspec_kw=dict(hspace=.62,wspace=.34))
    a=ax[0,0];left=np.zeros(5)
    for k,c,l in (('density',B,'Density (calculated)'),('band_gap',LB,'Band gap (HSE06)'),('stability',Y,'Stability (copy of density score)'),('semantic',LY,'Semantic relevance (rules)')):
        v=np.array([d['queries'][q]['weights'][k]*100 for q in Q]);a.barh(range(5),v,left=left,color=c,height=.62,edgecolor='white',lw=1.2,label=l)
        for i,(x,w) in enumerate(zip(left,v)): a.text(x+w/2,i,f'{w:.0f}',ha='center',va='center',fontsize=6.2,color='white' if c==B else INK)
        left+=v
    a.set_yticks(range(5),[QN[q] for q in Q]);a.invert_yaxis();a.set_xlim(0,100);a.set_xlabel('Weight in the utility (%)');a.tick_params(axis='y',length=0)
    a.legend(loc='lower center',bbox_to_anchor=(.18,1.0),ncol=2,handlelength=.9,columnspacing=.8,handletextpad=.4);let(a,'a',-.52,1.02)
    a=ax[0,1]
    for i,q in enumerate(Q):
        e=d['queries'][q];a.plot([e['eta_density']*100,e['eta_gap']*100],[i,i],color='#ddd',lw=1.5,zorder=1)
        a.scatter(e['eta_density']*100,i,color=B,s=34,zorder=3,label='Density class alone' if i==0 else None);a.scatter(e['eta_gap']*100,i,color=LB,marker='D',s=26,zorder=3,label='Band-gap class alone' if i==0 else None)
        a.text(103,i,e['distinct_utilities'],va='center',ha='left',fontsize=6.6)
    a.text(103,-.75,'distinct\nvalues',fontsize=6,ha='left',va='bottom')
    a.set_yticks(range(5),['']*5);a.set_ylim(4.5,-.5);a.set_xlim(0,100);a.set_xlabel('Utility variance explained (%)');a.tick_params(axis='y',length=0)
    a.legend(loc='lower center',bbox_to_anchor=(.5,1.0),ncol=2,handletextpad=.1,columnspacing=.8);let(a,'b',-.05,1.02)
    a=ax[1,0];K=['<1.0','1.0-1.5','1.5-1.8','1.8-2.0','>=2.0'];m=d['missing_gap_by_density_bin'];v=[100*m[k][0]/m[k][1] for k in K]
    a.bar(range(5),v,color=MI,width=.62)
    for i,(k,x) in enumerate(zip(K,v)): a.text(i,x+2,f'{x:.0f}%',ha='center');a.text(i,-21,f'n = {m[k][1]:,}',ha='center',fontsize=5.8,color='#555')
    a.axhline(100*d['missing_gap']/d['n'],color='#444',lw=.7,ls='--');a.text(4.45,100*d['missing_gap']/d['n']+1.5,'whole catalogue 47%',ha='right',fontsize=6)
    a.set_xticks(range(5),[k.replace('-','–').replace('>=','≥ ').replace('<','< ') for k in K]);a.set_ylim(0,112);a.set_yticks([0,25,50,75,100]);a.set_ylabel('No HSE06 band gap (%)');a.set_xlabel('Density class (g/cm$^3$)',labelpad=11);let(a,'c',-.2,1.0)
    a=ax[1,1];y=np.array(d['queries']['q3_lightweight_storage']['utility']);u=sorted(set(y));w=.012
    for x in u:
        o=int(((y==x)&~miss).sum());n=int(((y==x)&miss).sum())
        if o:a.bar(x,o,width=w,color=B)
        if n:a.bar(x,n,width=w,color=MI)
    a.set_yscale('log');a.set_ylim(1,2e4);a.set_xlabel('Utility for “lightweight gas storage”');a.set_ylabel('Records (log scale)')
    a.bar(0,0,color=B,label='Band gap observed');a.bar(0,0,color=MI,label='Band gap missing, masked');a.set_xlim(.38,1.0);a.legend(loc='upper left',bbox_to_anchor=(-.02,1.2),ncol=2,handlelength=.9,columnspacing=1)
    for x in u:
        if ((y==x)&miss).any() and x>.89: a.annotate(f'{int((y==x).sum()):,}',(x,(y==x).sum()),xytext=(0,2),textcoords='offset points',ha='center',fontsize=6)
        if x>.9: a.annotate(f'{int((y==x).sum())}',(x,(y==x).sum()),xytext=(0,2),textcoords='offset points',ha='center',fontsize=6)
    let(a,'d',-.16,1.0);save(f,'fig_anatomy');print(u)

def missing_flow():
    R=list(csv.DictReader(open('/home/user/qmof-rec/artifacts/final_scenario_rules/benchmark/rankings_all_topk.csv')))
    n=C.Counter();m=C.Counter()
    for r in R:
        if r['query_id']=='q3_lightweight_storage': n[r['method']]+=1;m[r['method']]+=r['availability_mask'].split('|')[1]=='0'
    print({k:(m[k],n[k]) for k in n})
    return {k:(m[k],n[k]) for k in n}

def faults():
    d=json.load(open('/home/user/an/fault.json'))['counts']
    F=['Wrong number','Wrong unit','Wrong rank','Reversed comparison','Missing value given as 0 eV','Fallback called an observed input','Masked score called used','Wrong fallback value','Wrong functional','Calculation called a measurement','Proxy called a measurement','Rule called a trained model']
    K=['full','no availability','no ranking-use flags','no source fields','no rules, inputs, fallbacks','no evidence types','no tracing']
    L=['Full trace','Availability','Ranking-use\nflags','Source\nfields','Rules, inputs,\nfallbacks','Evidence\ntypes','All\ntracing']
    f,axs=plt.subplots(1,2,figsize=(W,3.5),sharey=True,gridspec_kw=dict(wspace=.06))
    for ax,w,t in zip(axs,('false','true'),('Faulty statement','Matching true statement')):
        for i,x in enumerate(F):
            for j,k in enumerate(K):
                c=d[f'{x}|{k}|{w}'];ok=c['as_designed']==c['n'];bad=c.get('supported',0) if w=='false' else 0
                assert ok or c['as_designed']==0
                col=A if ok else (O if bad else '#e9e9e4');ax.add_patch(plt.Rectangle((j+.04,i+.06),.92,.88,fc=col,ec='none'))
                ax.text(j+.5,i+.5,'✓' if ok else ('✗' if bad else '?'),ha='center',va='center',color='white' if ok else INK,fontsize=7,family='DejaVu Sans')
        ax.set_xlim(0,7);ax.set_ylim(12,0);ax.set_xticks(np.arange(7)+.5,L,rotation=55,ha='right',rotation_mode='anchor',fontsize=6.3);ax.set_yticks(np.arange(12)+.5,F);ax.tick_params(length=0)
        for s in ax.spines.values(): s.set_visible(False)
        ax.set_title(t,pad=5);ax.axvline(1,color='#444',lw=.8)
    
    h=[plt.Rectangle((0,0),1,1,fc=c) for c in (A,'#e9e9e4',O)]
    f.legend(h,['✓ correct verdict','? cannot be checked','✗ false statement accepted'],loc='lower center',ncol=3,bbox_to_anchor=(.5,-.17),prop={'family':['Liberation Sans','DejaVu Sans'],'size':6.5},handlelength=1)
    let(axs[0],'a',-.03,1.0);let(axs[1],'b',-.012,1.0);[x.text(4,14.9,'Trace information removed',ha='center',fontsize=6.5) for x in axs];save(f,'fig_faults')

def tol():
    d=json.load(open('/home/user/an/tol.json'));t=np.array(d['tolerance'])*100
    f,axs=plt.subplots(1,2,figsize=(W,2.3),sharey=True,gridspec_kw=dict(wspace=.12))
    for ax,p,n,l in zip(axs,('density','band_gap'),('Density','Band gap'),'ab'):
        for k,ls in (('1','-'),('2','--'),('3',':')): ax.plot(t,np.array(d[p]['true_accepted'][k])*100,color=B,ls=ls,lw=1.5,label=f'True, rounded to {k} decimal'+('s' if k>'1' else ''))
        ax.plot(t,np.array(d[p]['wrong_accepted'])*100,color=O,lw=1.8,label="Another material's value")
        for x,s in ((.5,'0.5%'),(2,'2%')): ax.axvline(x,color='#777',lw=.6);ax.text(x*1.06,103,s,fontsize=6,color='#444',va='bottom')
        ax.set_xscale('log');ax.set_xticks([.01,.1,1,10],['0.01','0.1','1','10']);ax.set_xlim(.01,10);ax.set_ylim(-2,102);ax.set_xlabel('Relative tolerance (%)');ax.set_title(n,pad=11);let(ax,l,-.03,1.07)
    axs[0].set_ylabel('Statements accepted (%)');h,l=axs[0].get_legend_handles_labels();f.legend(h,l,loc='lower center',ncol=4,bbox_to_anchor=(.5,-.17),columnspacing=1.2);save(f,'fig_tolerance')


QA='/home/user/qmof-rec/audit/results/';LR='/home/user/llmrun/'
from math import comb
def exact(k,n,al=.05):
    F=lambda p,k:sum(comb(n,i)*p**i*(1-p)**(n-i) for i in range(k+1))
    def solve(f):
        a,b=0.,1.
        for _ in range(60):
            m=(a+b)/2
            if f(m): a=m
            else: b=m
        return a
    lo=0. if k==0 else solve(lambda p:1-F(p,k-1)<al/2); hi=1. if k==n else solve(lambda p:F(p,k)>al/2)
    return lo,hi

def agreement():
    S=[('Pilot, rule-based',QA+'pilot_eval.json'),('Held-out, hand-written',QA+'heldout_oracle_eval.json'),('Held-out, Llama 3.1 8B',LR+'heldout_llm_eval.json'),('Held-out, Qwen2.5 7B',LR+'heldout_qwen2_5_7b_eval.json'),('Held-out, Llama 3.2 3B',LR+'heldout_llama3_2_3b_eval.json'),('Held-out, rule-based',QA+'heldout_eval.json')]
    f,axs=plt.subplots(1,2,figsize=(W,2.6),gridspec_kw=dict(wspace=.95,width_ratios=[1.35,1]))
    a=axs[0];rep=[]
    for i,(n,q) in enumerate(S):
        d=json.load(open(q))
        for k,c,mk,o in (('with_tracing',B,'o',-.19),('without_tracing',Y,'D',.19)):
            m=d[k]['metrics'];x=round(m['accuracy']*40);l,h=exact(x,40);rep.append((n,k,x,round(l*100,1),round(h*100,1),round(m['macro_f1'],3),round(m['kappa'],3),m['false_supported'],m['unparsed']))
            a.plot([l*100,h*100],[i+o]*2,color=c,lw=1.3);a.scatter(x*2.5,i+o,color=c,marker=mk,s=24,zorder=3,clip_on=False,label=('With tracing' if k[4]=='_' else 'Without tracing') if i==0 else None)
            a.text(108,i+o,x,va='center',ha='center',fontsize=6)
    a.text(108,-.62,'of 40',ha='center',fontsize=6);a.set_yticks(range(len(S)),[n for n,_ in S]);a.set_ylim(len(S)-.5,-.5);a.set_xlim(0,100);a.set_xlabel('Correct verdicts (%), 95% interval');a.tick_params(axis='y',length=0)
    a.legend(loc='lower center',bbox_to_anchor=(.4,1.03),ncol=2,handletextpad=.1);let(a,'a',-.5,1.02)
    a=axs[1];n=['Evidence type','Missing inputs','Record conflicts','Numerical comparison','Unsupported application'];v=[1,5,7,8,8]
    a.barh(n,[8]*5,color='#e9e9e4',height=.55);a.barh(n,v,color=[Y]*5,height=.55);a.invert_yaxis()
    for i,x in enumerate(v): a.text(8.2,i,f'{x} of 8',va='center',fontsize=6.3)
    a.set_xlim(0,8);a.set_xticks(range(0,9,2));a.set_xlabel('Correct verdicts without tracing');a.tick_params(axis='y',length=0);let(a,'b',-.78,1.02)
    save(f,'fig_agreement');[print(*x) for x in rep]

CN=['C1_bare','C2_values','C3_provenance','C4_feedback'];CL=['Bare','Values','Provenance','Feedback']
def boot(rows,key,n=10000):
    # resample recommendations (all conditions together)
    rng=np.random.default_rng(42);P=sorted({key(r) for r in rows});T=np.zeros((len(P),4,2))
    for r in rows:
        i=P.index(key(r));j=CN.index(r['condition']);T[i,j]+=[sum(c['verdict']!='supported' for c in r['claims']),len(r['claims'])]
    ix=rng.integers(0,len(P),(n,len(P)));S=T[ix].sum(1);sh=S[...,0]/S[...,1];o=T.sum(0);o=o[:,0]/o[:,1]
    ci=np.percentile(sh,[2.5,97.5],axis=0);d=lambda a,b:(o[b]-o[a],*np.percentile(sh[:,b]-sh[:,a],[2.5,97.5]))
    return o,ci,{'values-bare':d(0,1),'prov-values':d(1,2),'fb-prov':d(2,3),'fb-values':d(1,3)}
def llm():
    M=[('Llama 3.1 8B',LR+'exp/explanations.jsonl'),('Qwen2.5 7B',LR+'exp_qwen/explanations.jsonl')]
    f,axs=plt.subplots(1,3,figsize=(W,2.3),gridspec_kw=dict(wspace=.3,width_ratios=[1,1,1.15]))
    for k,(n,q) in enumerate(M):
        rows=[json.loads(l) for l in open(q)];a=axs[k]
        tot=[C.Counter(c['verdict'] for r in rows if r['condition']==x for c in r['claims']) for x in CN];left=np.zeros(4)
        for v,c,l in (('supported',A,'Supported'),('contradicted',O,'Contradicted'),('insufficient_evidence','#cfcfc8','Insufficient evidence')):
            y=np.array([t[v]/sum(t.values())*100 for t in tot]);a.barh(range(4),y,left=left,color=c,height=.62,edgecolor='white',lw=1,label=l)
            for i,(x,w) in enumerate(zip(left,y)):
                if w>=7:a.text(x+w/2,i,tot[i][v],ha='center',va='center',fontsize=6.2,color='white' if c!='#cfcfc8' else INK)
            left+=y
        a.set_yticks(range(4),CL if k==0 else ['']*4);a.invert_yaxis();a.set_xlim(0,100);a.set_xlabel('Share of claims (%)');a.tick_params(axis='y',length=0);a.set_title(n);let(a,'ab'[k],-.04,1.0)
        o,ci,d=boot(rows,lambda r:r['qmof_id']);print(n,[dict(t) for t in tot],o.round(3),ci.round(3));print({x:tuple(np.round(y,3)) for x,y in d.items()})
        full=[sum(all(c['verdict']=='supported' for c in r['claims']) for r in rows if r['condition']==x) for x in CN];print('fully',full)
        b=axs[2];off=(-.12,.12)[k];col=(B,Y)[k]
        for i in range(4): b.plot([i+off]*2,ci[:,i]*100,color=col,lw=1.3);b.scatter(i+off,o[i]*100,color=col,marker='os'[k],s=24,zorder=3,label=n if i==0 else None)
    b.set_xticks(range(4),CL,fontsize=6.3,rotation=25,ha='right',rotation_mode='anchor');b.set_ylim(0,102);b.set_ylabel('Unsupported claims (%)',labelpad=1);b.legend(loc='upper right');let(b,'c',-.1,1.0)
    h,l=axs[0].get_legend_handles_labels();f.legend(h,l,loc='lower center',ncol=3,bbox_to_anchor=(.33,-.15),handlelength=1);save(f,'fig_llm')

def workflow():
    f=plt.figure(figsize=(W,4.9));ax=f.add_axes([0,.0,1,1]);ax.set_xlim(0,760);ax.set_ylim(592,0);ax.axis('off')
    def box(x,y,w,h,name,lines,fc='white',ec='#555',lw=.8,fs=6.6):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=7',fc=fc,ec=ec,lw=lw));ax.text(x+9,y+20,name,fontsize=7.4,fontweight='bold',va='baseline')
        for i,l in enumerate(lines): ax.text(x+9,y+37+15.5*i,l,fontsize=fs,color='#222',va='baseline')
    L='#e3eefb'
    box(20,30,215,86,'QMOF-Rec',['5 queries, 10 seeds, 14 methods','Missing values masked'])
    box(272,30,215,86,'Execution traces',['Value, evidence type, source,','availability, rule, fallback,','use in ranking'],L,B)
    box(525,30,215,86,'Provenance graph',['PROV-O, QUDT, SKOS','Written only if SHACL validation','passes; identified by its hash'],L,B)
    box(20,162,215,86,'Explanation text',['From templates or a','language model'])
    box(272,162,215,86,'Claim frame',['Kind, material, property, values','Unparsed text stays visible'],L,B)
    box(525,162,215,86,'Rule-based verifier',['One fixed rule per claim kind','Reads evidence through SPARQL','Returns verdict, evidence, reason'],L,B)
    def arr(*p):
        if len(p)>2: ax.plot([a for a,_ in p[:-1]],[b for _,b in p[:-1]],color='#555',lw=.9)
        ax.annotate('',xy=p[-1],xytext=p[-2],arrowprops=dict(arrowstyle='-|>',color='#555',lw=.9,shrinkA=0,shrinkB=0,mutation_scale=8))
    arr((235,73),(272,73));arr((487,73),(525,73));arr((128,116),(128,162));arr((235,205),(272,205));arr((487,205),(525,205));arr((632,116),(632,162))
    ax.text(4,16,'a',fontsize=9,fontweight='bold');ax.text(4,286,'b',fontsize=9,fontweight='bold');ax.text(20,286,'One recommended material, qmof-01be70a (lightweight storage)',fontsize=7.4,fontweight='bold')
    T=[('What the ranking shows','What the trace records'),('Band gap: empty; score 0.0','HSE06 value missing; score set to 0.0, then masked; not used in ranking'),('Stability score: 1.0','Heuristic proxy; copied from the density bin; no stability value exists')]
    for i,(a,b) in enumerate(T):
        y=310+i*24
        if i: ax.plot([20,740],[y-8,y-8],color='#ddd',lw=.6)
        for x,t in ((20,a),(235,b)): ax.text(x,y+7,t,fontsize=6.8,fontweight='bold' if i==0 else 'normal',va='center')
    R=[('“has a calculated band gap of 0 eV”','Insufficient evidence','The value is missing; 0.0 is a fallback score','#cfcfc8'),('“ranking used an observed band gap”','Contradicted','The trace declares a fallback for this input',O),('“band-gap score set to 0.0 because the value was unavailable”','Supported','Missing input and fallback both recorded',B)]
    ax.text(20,406,'Claim',fontsize=6.8,fontweight='bold');ax.text(335,406,'Verdict',fontsize=6.8,fontweight='bold');ax.text(480,406,'Evidence cited',fontsize=6.8,fontweight='bold')
    for i,(c,v,e,col) in enumerate(R):
        y=436+i*30;ax.plot([20,740],[y-15,y-15],color='#ddd',lw=.6);ax.text(20,y,c,fontsize=6.6,va='center');ax.add_patch(FancyBboxPatch((335,y-9),128,18,boxstyle='round,pad=0,rounding_size=6',fc=col,ec='none'));ax.text(399,y,v,fontsize=6.6,va='center',ha='center',color='white' if col==B else INK);ax.text(480,y,e,fontsize=6.6,va='center')
    ax.set_ylim(520,0);f.set_size_inches(W,W*520/760);save(f,'fig1_workflow')

def missing():
    R=list(csv.DictReader(open('/home/user/qmof-rec/audit/coding/missing_gap_coding.csv')))
    D={(r['model'][:4],r['condition'],r['qmof_id']):r['pass2'] for r in R};K=('M1_row','M2_values','M3_provenance');col={'misleading':O,'silent':'#e6e8ea','disclosed':B}
    Q=sorted({r['qmof_id'] for r in R},key=lambda q:(-sum(D[m,'M1_row',q]=='misleading' for m in ('llam','qwen')),D['llam','M1_row',q]!='misleading',-sum(D['qwen',k,q]=='disclosed' for k in K),q))
    f,ax=plt.subplots(figsize=(W,2.05));Y0=0
    for m,n in (('llam','Llama 3.1 8B'),('qwen','Qwen2.5 7B')):
        ax.text(-9.6,Y0-.75,n,fontsize=7,fontweight='bold',va='center')
        for i,(k,l) in enumerate(zip(K,('Empty cell','“missing” stated','Provenance'))):
            y=Y0+i;ax.text(-.5,y+.45,l,ha='right',va='center',fontsize=6.6);n_=C.Counter(D[m,k,q] for q in Q)
            for j,q in enumerate(Q):
                c=D[m,k,q];ax.add_patch(plt.Rectangle((j+.06,y+.06),.88,.78,fc=col[c],ec='none'))
            for x,c in ((32,'misleading'),(35,'disclosed'),(38,'silent')): ax.text(x,y+.45,n_[c],ha='center',va='center',fontsize=6.8,color=INK if n_[c] else '#aaa')
        Y0+=4.5
    for x,l in ((32,'mis-\nleading'),(35,'dis-\nclosed'),(38,'silent')): ax.text(x,-.25,l,ha='center',va='bottom',fontsize=6,color='#555')
    ax.text(15,Y0-1.0,'30 materials, one column each, in the same order for both writers',ha='center',va='center',fontsize=6.4,color='#555')
    ax.set_xlim(-9.8,39.5);ax.set_ylim(Y0-.6,-1.6);ax.axis('off')
    h=[plt.Rectangle((0,0),1,1,fc=col[c]) for c in ('misleading','disclosed','silent')];f.legend(h,['Misleading statement','Says that it is missing','Band gap not mentioned'],loc='lower center',ncol=3,bbox_to_anchor=(.5,-.06),handlelength=1);save(f,'fig_missing')

def extraction():
    d=json.load(open('/home/user/an/clustered.json'))['extraction'];T=[('property value','Property values'),('score','Scores'),('provenance or missing input','Provenance, missing inputs'),('other property','Other properties'),('inference or suitability','Inferences and suitability')]
    f,axs=plt.subplots(1,2,figsize=(W,1.95),gridspec_kw=dict(wspace=.62,width_ratios=[1.25,1]))
    def bars(a,rows,S):
        for i,c in enumerate(rows):
            n=sum(c.values());left=0
            for s,k,l in S:
                x=sum(c.get(z,0) for z in s);a.barh(i,100*x/n,left=left,color=k,height=.62,edgecolor='white',lw=1,label=l if i==0 else None)
                if 100*x/n>6: a.text(left+50*x/n,i,x,ha='center',va='center',fontsize=6.2,color='white' if k in (A,O,B) else INK)
                left+=100*x/n
            a.text(101.5,i,n,va='center',fontsize=6.2,color='#555')
        a.invert_yaxis();a.set_xlim(0,100);a.tick_params(axis='y',length=0)
    a=axs[0];bars(a,[d['by_type'][k] for k,_ in T],[(('faithful',),A,'Captured'),(('altered',),Y,'Altered'),(('found but unparsed',),MI,'Found, not parsed'),(('missed',),O,'Missed')]);a.set_yticks(range(5),[l for _,l in T]);a.set_xlabel('Statements in the text (%)');a.legend(loc='lower center',bbox_to_anchor=(.3,1.0),ncol=4,handlelength=.9,columnspacing=.8,handletextpad=.4);let(a,'a',-.52,1.02)
    b=axs[1];W_=[('llama3.1:8b-instruct-q4_K_M','Llama 3.1 texts'),('qwen2.5:7b','Qwen2.5 texts')]
    bars(b,[d['by_writer'][k]['claims'] for k,_ in W_],[(('faithful',),A,'Faithful'),(('altered','invented value'),Y,'Altered'),(('unparsed',),MI,'Unparsed'),(('duplicate','not a claim'),'#e6e8ea','Not a new claim')]);b.set_yticks(range(2),[l for _,l in W_]);b.set_ylim(2.2,-.5);b.set_xlabel('Extracted claims (%)');b.legend(loc='lower center',bbox_to_anchor=(.35,1.0),ncol=4,handlelength=.9,columnspacing=.8,handletextpad=.4);let(b,'b',-.38,1.02);save(f,'fig_extraction')

def scale():
    d=json.load(open('/home/user/an/scale.json'));f,axs=plt.subplots(1,2,figsize=(W*.86,1.95),gridspec_kw=dict(wspace=.38));x=[r['triples'] for r in d]
    a=axs[0];a.plot(x,[r['build_s'] for r in d],color=B,marker='o',ms=4,lw=1.5,label='Build graph');v=[(r['triples'],r['shacl_s']) for r in d if 'shacl_s' in r];a.plot(*zip(*v),color=O,marker='D',ms=4,lw=1.5,label='SHACL validation');a.set_ylabel('Time (s)')
    b=axs[1];b.plot(x,[r['verify_ms_median']/1000 for r in d],color=B,marker='o',ms=4,lw=1.5,label='Median claim');b.plot(x,[r['verify_ms_p95']/1000 for r in d],color=O,marker='D',ms=4,lw=1.5,label='95th percentile');b.set_ylabel('Time per claim (s)')
    for z,l in ((a,'a'),(b,'b')): z.set_xscale('log');z.set_yscale('log');z.set_xlabel('Triples in the graph');z.legend(loc='lower center',bbox_to_anchor=(.5,1.0),ncol=2,columnspacing=1);let(z,l,-.16,1.0)
    save(f,'fig_scale')

if __name__=='__main__':
    for n in sys.argv[1:]: globals()[n]()
