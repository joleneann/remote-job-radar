"""Print the parts of each ad that decide eligibility: python scripts/show.py open,check START END"""
import json,re,sys
R=[json.loads(l) for l in open('raw/judged.jsonl',encoding='utf-8')]
S=re.compile(r"remote|time ?zone|\bindia\b|apac|countr|based in|located|resid|authori[sz]|eligib|sponsor|visa|hybrid|office|anywhere|worldwide|\bhours\b|overlap|contractor|\$\s?\d{2,3},?\d|salary|US\b.{0,20}only",re.I)
g=[(i,r) for i,r in enumerate(R) if r['group'] in sys.argv[1].split(',')]
print(len(g))
for i,r in g[int(sys.argv[2]):int(sys.argv[3])]:
    t=r['text']; bits=[]; used=-1; n=0
    for m in S.finditer(t):
        if m.start()<used: continue
        a=max(0,m.start()-45); b=min(len(t),m.end()+65); bits.append(t[a:b]); used=b; n+=b-a
        if n>420: break
    print(f"#{i} {r['company'][:26]} | {r['title'][:80]} | LOC {r['location'][:90]} | {r['pay'][:40]} | {r['posted'][2:]}\n   "+' ~ '.join(bits))
