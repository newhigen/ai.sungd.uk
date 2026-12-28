# -*- coding: utf-8 -*-
"""소식 쌓기 — news_judged.json(judge.py 가 가른 것)을 news.json 에 더하고 6주 지난 것을 news_old.json 으로 옮긴다(버린 소식은 지운다). 토큰 0.
그리기는 index.html 이 여는 때 한다."""
import json, os, re, datetime
from find_video import find, length

KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).date()
KEEP_DAYS = 42

state = json.load(open('news.json', encoding='utf-8')) if os.path.exists('news.json') else {'items': []}
def tidy(t):  # 줄 끝의 HN 점수와 앞의 도메인은 뗀다 — 화면이 점수를 따로 붙인다
    return re.sub(r'^[a-z0-9-]+(\.[a-z0-9-]+)+ — ', '', re.sub(r'\s*[—(-]\s*HN \d+\s*점?\)?$', '', t.strip()))

items = {i['key']: dict(i, line=tidy(i['line'])) for i in state['items']}

# ── 쌓기 ──
try:
    cands = {c['key']: c for c in json.load(open('news_new.json', encoding='utf-8'))}
    judged = json.load(open('news_judged.json', encoding='utf-8'))
except (OSError, ValueError):
    cands, judged = {}, []
added = 0
for j in judged if isinstance(judged, list) else []:
    base = cands.get(j.get('of') or j.get('key'))
    if not base or j.get('group') not in ('try', 'know', 'buzz', 'event', 'skip') or not j.get('line'): continue
    sub = bool(j.get('of'))
    items[j['key']] = dict(
        key=j['key'], of=j.get('of'), title='' if sub else base['title'], group=j['group'], line=tidy(j['line']), short=(j.get('short') or j['line'].split(' — ')[0]).strip(),
        note=(j.get('note') or '').strip(), w=int(j.get('w') or 1), event=j.get('event') or '',
        url=(j.get('url') or base['url']) if sub else base['url'], co=(base.get('src') == 'svc' and j.get('co')) or base['co'], date=base['date'],
        pts=0 if sub else base['pts'], hn=None if sub else base.get('hn'), gn=(base.get('gn') or {}).get('tid') if not sub else None,
        demo=j.get('demo') if str(j.get('demo') or '').startswith('http') else None, demo_as='보기' if j.get('demo_as') == '보기' else '듣기',
        s=[str(t).strip() for t in (j.get('s') or []) if str(t).strip()][:3] if j['group'] in ('try', 'know', 'buzz') else [],
        b=[p for p in (j.get('b') or []) if isinstance(p, str) and 1 < len(p) <= 30 and any(p in str(t) for t in (j.get('s') or []))][:4],  # s 에서 굵게 보일 말
        thread=str(j.get('thread') or '').strip()[:20],
        all=[x for x in (j.get('all') or []) if isinstance(x, dict) and x.get('name')] if j['group'] == 'event' else [])
    added += 1
cut = (TODAY - datetime.timedelta(days=KEEP_DAYS)).isoformat()
order = lambda xs: sorted(xs, key=lambda i: (i['date'], i['key']), reverse=True)
state['items'] = order(i for i in items.values() if i['date'] >= cut)
# ── 6주가 지난 것은 따로 둔다 — 소식 탭은 news.json 만 받고, 「전체」를 눌렀을 때만 news_old.json 을 받는다 ──
gone = {i['key']: i for i in items.values() if i['date'] < cut and i['group'] != 'skip'}
if gone:
    old = json.load(open('news_old.json', encoding='utf-8'))
    old['items'] = order({**{i['key']: i for i in old['items']}, **gone}.values())
    json.dump(old, open('news_old.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
# ── 데모 영상: 공식 글에서 한 번만 찾는다. 글을 못 받았으면 사흘 동안 다시 본다 ──
new3 = (TODAY - datetime.timedelta(days=3)).isoformat()
for i in state['items']:
    if i.get('video') and not i.get('vsec') and i['date'] >= new3: i['vsec'] = length(i['video'])   # 길이(초). 0 이면 화면이 「영상」이라고 적는다
    if 'video' in i or i.get('of') or i['group'] not in ('try', 'know', 'event') or not (i['date'] >= new3 or os.environ.get('VIDEO_ALL')): continue
    v = find(i['url'])
    if v is not None: i['video'] = v
    if v: i['vsec'] = length(v)
if added: state['judged_at'] = int(datetime.datetime.now(KST).timestamp())
json.dump(state, open('news.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'소식 {added}개 쌓음 · 모두 {len(state["items"])}개')
