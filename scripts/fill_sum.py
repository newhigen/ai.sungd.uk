# -*- coding: utf-8 -*-
"""빈 요약 채우기 — 원문을 못 받아 요약(s)이 빈 소식을 다시 받아 요약한다. news.json 과 news_old.json 모두 본다.

  python scripts/fill_sum.py         모으기(토큰 0). 채울 글이 있으면 sum_new.json 을 쓰고 sum_has_new=true
  python scripts/fill_sum.py save    sum_judged.json(judge.py 가 쓴 것)의 s, b 를 넣는다(토큰 0)

원문이 안 오면 try_ 를 하나 올리고 TRIES 번까지만 본다. 한 번에 MAX 개까지, 최근 것부터."""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
from body import body

FILES, TRIES, MAX = ('news.json', 'news_old.json'), 3, 40


def load(p): return json.load(open(p, encoding='utf-8'))
def dump(p, d): json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def collect():
    D = {f: load(f) for f in FILES}
    todo = [i for d in D.values() for i in d['items'] if i['group'] in ('try', 'know', 'buzz') and not i.get('of') and not i.get('s') and i.get('try_', 0) < TRIES][:MAX]
    with ThreadPoolExecutor(4) as p: B = list(p.map(lambda i: body(i['url'])[:6000], todo))
    for i in todo: i['try_'] = i.get('try_', 0) + 1
    new = [dict(key=i['key'], title=i.get('title') or i['line'], line=i['line'], body=b) for i, b in zip(todo, B) if len(b) > 60]
    for f, d in D.items(): dump(f, d)
    dump('sum_new.json', new)
    print(f'요약이 빈 소식 {len(todo)}개, 원문을 받은 것 {len(new)}개', [i['line'][:30] for i, b in zip(todo, B) if len(b) <= 60])
    if os.environ.get('GITHUB_OUTPUT'): open(os.environ['GITHUB_OUTPUT'], 'a').write(f"sum_has_new={'true' if new else 'false'}\n")


def save():
    try: J = {j['key']: j for j in load('sum_judged.json')}
    except (OSError, ValueError): J = {}
    n = 0
    for f in FILES:
        d = load(f)
        for i in d['items']:
            s = [str(t).strip() for t in (J.get(i['key']) or {}).get('s') or [] if str(t).strip()][:3]
            if not s or i.get('s'): continue
            i['s'], n = s, n + 1
            i['b'] = [p for p in J[i['key']].get('b') or [] if isinstance(p, str) and 1 < len(p) <= 30 and any(p in t for t in s)][:4]
            i.pop('try_', None)
        dump(f, d)
    print(f'요약 {n}개 채움')


if __name__ == '__main__': save() if sys.argv[1:] == ['save'] else collect()
