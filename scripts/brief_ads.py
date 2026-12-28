"""One tight block per chosen ad: where, pay, experience, first line. Args: "company~title" ..."""
import json,re,sys
R=[json.loads(l) for l in open('raw/judged.jsonl',encoding='utf-8')]
L=re.compile(r"\bindia\b|anywhere|worldwide|globally|time ?zone|overlap|authori[sz]ed to|eligible to work|right to work|hybrid|in-office|based in|must be located|must reside|located in|remote (within|in|from|\(|-|role|position)|fully remote|hire",re.I)
P=re.compile(r"(\$|€|£|USD|INR|₹) ?\d[\d,.]*[kK]?|salary range|OTE\b|LPA",re.I); Y=re.compile(r"\d+\+?( ?[-–] ?\d+)? ?\+? years",re.I)
seen=set()
for a in sys.argv[1:]:
    c,_,t=a.partition('~')
    n=0
    for r in R:
        if c.lower() in r['company'].lower() and t.lower() in r['title'].lower() and r['group'] in('open','check','unstated'):
            k=(r['company'].lower(),r['title'].lower())
            if k in seen: continue
            seen.add(k); n+=1
            x=re.sub(r'<[^>]+>|\{[^}]*\}',' ',r.get('text') or ''); x=re.sub(r'\s+',' ',x)
            def g(p,m,w): 
                o=[]; last=-999
                for h in p.finditer(x):
                    if h.start()-last<w: continue
                    last=h.start(); o.append(x[max(0,h.start()-45):h.end()+75])
                    if len(o)>=m: break
                return ' ~ '.join(o)
            print(f"\n## {r['company']} | {r['title'][:75]} | {r['location'][:50]} | {r['pay'][:30]} | {r['posted'][:10]} | {r['group']} | {len(x)}\nIS {x[:130]}\nWHERE {g(L,6,130)}\nPAY {g(P,3,100)}\nYRS {g(Y,2,60)}")
    if not n: print('NONE',a)
