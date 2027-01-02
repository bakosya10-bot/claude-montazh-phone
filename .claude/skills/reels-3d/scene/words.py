# words.txt: "сөз басы соңы" әр жолда, фразалар арасында бос жол, * = жуан екпін
import json
C=[]
for b in open('words.txt',encoding='utf8').read().strip().split('\n\n'):
    f=[]
    for l in b.split('\n'):
        w,a,e=l.rsplit(' ',2); f.append([w.lstrip('*'),float(a),float(e),int(w[0]=='*')])
    C.append(f)
open('words.js','w',encoding='utf8').write('const SUBS='+json.dumps(C,ensure_ascii=False))
