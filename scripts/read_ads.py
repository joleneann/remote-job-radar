"""Print the deciding parts of chosen ads: python scripts/read_ads.py "company~title" ..."""
import json,re,sys
R=[json.loads(l) for l in open('raw/judged.jsonl',encoding='utf-8')]
K=re.compile(r"india|remote|anywhere|worldwide|global(ly)?\b|time ?zone|overlap|\bEST\b|\bPST\b|\bCET\b|authori[sz]|eligib|hybrid|on-?site|office|based in|located|reside|salary|compensation|\$ ?\d|€|£|years|contractor|hours",re.I)
for a in sys.argv[1:]:
    c,_,t=a.partition('~')
    for r in R:
        if c.lower() in r['company'].lower() and t.lower() in r['title'].lower():
            x=re.sub(r'<[^>]+>',' ',r.get('text') or ''); x=re.sub(r'\s+',' ',x)
            s=re.split(r'(?<=[.!?:;•])\s+',x); hits=[q[:210] for q in s if K.search(q)]
            print(f"\n## {r['company']} | {r['title']} | {r['location'][:70]} | {r['pay'][:40]} | {r['posted'][:10]} | {r['group']} | {r['url']}\n{x[:220]} ...\n- "+"\n- ".join(hits)[:1500])
