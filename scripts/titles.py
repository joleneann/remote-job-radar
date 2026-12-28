import json,re,sys
R=[json.loads(l) for l in open('raw/judged.jsonl',encoding='utf-8')]
skip=re.compile(r"^(lilt|alma|halter|stripe|weekday|pavago|huzzle|global pacific|shadow light|browserstack|koru)",re.I)
bad=re.compile(r"linguist|cold caller|intern\b|physicist|warehouse|manufactur|ux research|software eng|nurse|clinic|driver|collections",re.I)
g=[r for r in R if r['group'] in sys.argv[1].split(',') and not skip.match(r['company']) and not bad.search(r['title'])]
if len(sys.argv)>2: g=[r for r in g if r['source'] in sys.argv[2].split(',')]
if len(sys.argv)>3: g=g[int(sys.argv[3]):int(sys.argv[4])]
print(len(g))
for r in g: print(f"{r['company'][:20]}|{r['title'][:62]}|{re.sub('Remote ?.? ?|country','',r['location'])[:38]}|{re.sub('[^0-9KkA-Z$€£-]','',r['pay'])[:16]}|{r['posted'][2:7]}|{r['why'][-34:]}")
