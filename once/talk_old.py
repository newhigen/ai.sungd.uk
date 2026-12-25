# -*- coding: utf-8 -*-
"""한 번만 — news_old.json 의 지난 소식에 HN 반응을 붙인다. 15개씩 나눠 넷씩 나란히 판단하고, 된 것만 저장한다."""
import json, os, re, subprocess, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor
os.environ.update(TALK_FILE='news_old.json', TALK_DAYS='9999', TALK_MAX='0'); sys.path.insert(0, 'scripts')
import hn_talk as H
I = [i for i in json.load(open('news_old.json', encoding='utf-8'))['items'] if not i.get('of') and 'talk' not in i]
get, C = H.get, {}
def pre(u):
    for _ in range(3):
        C[u] = get(u)
        if C[u] is not None: return
with ThreadPoolExecutor(6) as p:
    list(p.map(pre, ['https://hn.algolia.com/api/v1/search?' + urllib.parse.urlencode({'query': H.norm(i['url']), 'restrictSearchableAttributes': 'url', 'tags': 'story', 'hitsPerPage': 10}) for i in I if not i.get('hn')]))
    ids = [i.get('hn') or H.by_url(i['url']) for i in I] if not setattr(H, 'get', lambda u: C[u] if u in C else get(u)) else []
    list(p.map(pre, [f"https://hacker-news.firebaseio.com/v0/item/{n}.json" for n in ids if n]))
    list(p.map(pre, [f"https://hn.algolia.com/api/v1/items/{n}" for n in ids if n and (C.get(f"https://hacker-news.firebaseio.com/v0/item/{n}.json") or {}).get('descendants', 0) >= H.FEW]))
print('못 받은 주소', sum(v is None for v in C.values()))
H.collect()
if sys.argv[1:] == ['dry']: sys.exit()
new = json.load(open('talk_new.json', encoding='utf-8')); parts = [new[k:k + 15] for k in range(0, len(new), 15)]
def judge(n):
    d = f'once/p{n}'; os.makedirs(d, exist_ok=True); os.symlink('../../scripts', d + '/scripts')
    json.dump(parts[n], open(d + '/talk_new.json', 'w', encoding='utf-8'), ensure_ascii=False)
    r = subprocess.run([sys.executable, 'scripts/judge.py', 'talk'], cwd=d, capture_output=True, encoding='utf-8'); print(n, r.stdout.strip(), r.stderr[-300:], flush=True)
    return json.load(open(d + '/talk_judged.json', encoding='utf-8')) if r.returncode == 0 else []
with ThreadPoolExecutor(4) as p: out = [x for r in p.map(judge, range(len(parts))) for x in r]
json.dump(out, open('talk_judged.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('판단한 것', len(out), '/', len(new)); H.save()
