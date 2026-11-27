import pickle, collections, sys, json, re, itertools
import stitch_core as sc
from mm import sexpr, size
labels,proofs=pickle.load(open('mm.pkl','rb'))
KW=dict(x.split("=") for x in sys.argv[4:]); KW={k:(v=="true" if v in("true","false") else v) for k,v in KW.items()}
K=int(sys.argv[1]); ITERS=int(sys.argv[2]); AR=int(sys.argv[3])
use=collections.Counter()
def walk(t):
    if t[0] in proofs: use[t[0]]+=1
    for a in t[1]: walk(a)
for p in proofs.values(): walk(p)
L=[l for l,_ in use.most_common() if size(proofs[l])>=2 and len(proofs[l][1])>0][:K]
Ls=set(L)
memo={}
def expand(t, env=None):
    lab,args=t
    if env is not None and re.fullmatch(r'H\d+',lab): return env[int(lab[1:])]
    args=[expand(a,env) for a in args]
    if lab in Ls:
        body=proofs[lab]
        return expand(body, args)  # body's H_i -> args
    return (lab,args)
def hole(t):
    lab,args=t
    if re.fullmatch(r'H\d+',lab): return '#'+lab[1:]
    return lab if not args else '('+lab+' '+' '.join(hole(a) for a in args)+')'
targets={l:hole(expand(proofs[l],[('H%d'%i,[]) for i in range(10)])) for l in L}
# corpus: all theorems NOT in L, expanded
corpus=[sexpr(expand(p)) for l,p in proofs.items() if l not in Ls]
orig=[sexpr(p) for l,p in proofs.items() if l not in Ls]
print('lemmas hidden',len(L),'corpus',len(corpus),'mean size factored',sum(map(len,orig))//len(orig),'expanded chars',sum(map(len,corpus))//len(corpus))
res=sc.compress(corpus, iterations=ITERS, max_arity=AR, threads=1, **KW)
j=res.json; print('ratio',round(j['compression_ratio'],3))
def canon(b):
    # rename holes by first occurrence
    m={};
    return re.sub(r'#\d+', lambda x: m.setdefault(x.group(0),'#%d'%len(m)), b)
# Stitch bodies may reference fn_i; inline them
bodies={a['name']:a['body'] for a in j['abstractions']}
def inl(b, depth=0):
    for _ in range(20):
        changed=False
        for n,bb in bodies.items():
            if n in b: pass
        break
    return b
abs_c=set(canon(a['body']) for a in j['abstractions'] if 'fn_' not in a['body'])
tc={l:canon(t) for l,t in targets.items()}
hit=[l for l,t in tc.items() if t in abs_c]
print('exact rediscovered (no nested fn)',len(hit),'/',len(L),hit)
for a in j['abstractions'][:ITERS]:
    match=[l for l,t in tc.items() if t==canon(a['body'])]
    print(f"{a['name']} uses={a['num_uses']} body={a['body'][:90]} {'== '+match[0] if match else ''}")
print('targets sample', list(tc.items())[:8])
# inline nested fn_i (beta-reduce) to compare against targets
def parse_s(s):
    tk=s.replace('(',' ( ').replace(')',' ) ').split(); i=0
    def p():
        nonlocal i
        t=tk[i]; i+=1
        if t=='(':
            xs=[]
            while tk[i]!=')': xs.append(p())
            i+=1; return xs
        return t
    return p()
def subst(b,args):
    if isinstance(b,str): return (args[int(b[1:])] if int(b[1:])<len(args) else b) if b.startswith("#") else b
    return [subst(x,args) for x in b]
def beta(t):
    if isinstance(t,str): return beta(parse_s(bodies[t])) if t in bodies else t
    t=[beta(x) for x in t]
    h=t[0]
    if isinstance(h,list): return beta(h+t[1:])  # flatten application head
    return t
def beta_app(t):
    if isinstance(t,str): return t
    t=[beta_app(x) for x in t]
    if isinstance(t[0],str) and t[0] in bodies:
        return beta_app(subst(parse_s(bodies[t[0]]),t[1:]))
    if isinstance(t[0],str) and t[0] in bodies: return t
    return t
def unparse(t): return t if isinstance(t,str) else '('+' '.join(unparse(x) for x in t)+')'
def full(name):
    b=parse_s(bodies[name])
    for _ in range(10):
        b=beta_app(b)
        # bare fn_i leaf (arity 0)
        b2=parse_s(re.sub(r'\bfn_\d+\b', lambda m: bodies[m.group(0)] if '#' not in bodies[m.group(0)] else m.group(0), unparse(b)))
        if b2==b: break
        b=b2
    return canon(unparse(b))
allc={full(a['name']):a['name'] for a in j['abstractions']}
hit2=[l for l,t in tc.items() if t in allc]
print('rediscovered incl nested',len(hit2),'/',len(L),hit2)
print('missed',[ (l,tc[l]) for l in tc if l not in hit2][:20])
