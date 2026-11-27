# minimal set.mm reader -> structural proof trees (essential-hyp args only)
import re, sys, json, collections
def toks(path, limit_p):
    txt=open(path).read()
    txt=re.sub(r'\$\((.|\n)*?\$\)','',txt)
    return txt.split()
def parse(path, limit_p=1500):
    T=toks(path,limit_p); i=0
    scopes=[{'f':[], 'e':[]}]   # active hyps in order: list of (label, kind, stmt)
    hypseq=[[]]
    labels={}   # label -> dict(kind, stmt, mand=[(lab,kind)])
    vars_f={}   # var -> f label (active)
    nP=0; proofs={}
    while i<len(T):
        t=T[i]
        if t=='${': hypseq.append([]); i+=1; continue
        if t=='$}': hypseq.pop(); i+=1; continue
        if t in('$c','$v','$d'):
            j=T.index('$.',i); i=j+1; continue
        lab=t; kw=T[i+1]
        if kw in('$f','$e','$a','$p'):
            j=i+2; stmt=[]
            while T[j] not in('$.','$='): stmt.append(T[j]); j+=1
            proof=None
            if T[j]=='$=':
                k=T.index('$.',j); proof=T[j+1:k]; j=k
            i=j+1
            if kw in('$f','$e'):
                hypseq[-1].append((lab,kw,stmt)); labels[lab]={'kind':kw,'stmt':stmt}; continue
            active=[h for s in hypseq for h in s]
            ess=[h for h in active if h[1]=='$e']
            vs=set(x for h in ess for x in h[2])|set(stmt)
            mand=[(h[0],h[1]) for h in active if (h[1]=='$e') or (h[1]=='$f' and h[2][1] in vs)]
            labels[lab]={'kind':kw,'stmt':stmt,'mand':mand}
            if kw=='$p':
                nP+=1
                try: proofs[lab]=decode(proof,mand,labels)
                except Exception as ex: pass
                if nP>=limit_p: break
        else: i+=1
    return labels, proofs
def decode(proof, mand, labels):
    # returns tree: (label, [args]) with only essential args kept; $e hyps of theorem -> ('HYP<i>',[])
    ehyps=[m[0] for m in mand if m[1]=='$e']
    def leaf_or_node(lab, args):
        L=labels[lab]
        if L['kind']=='$f': return None
        if L['kind']=='$e': return ('H%d'%ehyps.index(lab) if lab in ehyps else lab, [])
        ess=[a for (m,a) in zip(L['mand'],args) if m[1]=='$e']
        return (lab, ess)
    def arity(lab):
        L=labels[lab]; return 0 if L['kind'] in('$f','$e') else len(L['mand'])
    stack=[]
    if proof[0]=='(':
        k=proof.index(')'); plabs=[m[0] for m in mand]+proof[1:k]; s=''.join(proof[k+1:])
        saved=[]; n=0
        for ch in s:
            if ch=='Z': saved.append(stack[-1]); continue
            if 'U'<=ch<='Y': n=n*5+(ord(ch)-ord('U')+1); continue
            n=n*20+(ord(ch)-ord('A')+1)
            idx=n-1; n=0
            if idx<len(plabs):
                lab=plabs[idx]; a=arity(lab)
                args=stack[len(stack)-a:] if a else []
                if a: del stack[len(stack)-a:]
                stack.append(leaf_or_node(lab,args))
            else: stack.append(saved[idx-len(plabs)])
    else:
        for lab in proof:
            a=arity(lab); args=stack[len(stack)-a:] if a else []
            if a: del stack[len(stack)-a:]
            stack.append(leaf_or_node(lab,args))
    assert len(stack)==1
    return stack[0]
def size(t): return 1+sum(size(a) for a in t[1])
def sexpr(t): return t[0] if not t[1] else '('+t[0]+' '+' '.join(sexpr(a) for a in t[1])+')'
if __name__=='__main__':
    labels,proofs=parse('data_mm/set.mm', int(sys.argv[1]))
    print('theorems decoded',len(proofs))
    use=collections.Counter()
    def walk(t):
        if labels.get(t[0],{}).get('kind')=='$p': use[t[0]]+=1
        for a in t[1]: walk(a)
    for p in proofs.values(): walk(p)
    print('top used lemmas',use.most_common(15))
    print('mean size',sum(size(p) for p in proofs.values())/len(proofs))
    print(sexpr(proofs['syl']) if 'syl' in proofs else '', '|', sexpr(proofs.get('mpd',('?',[]))))
    import pickle; pickle.dump((labels,proofs),open('mm.pkl','wb'))
