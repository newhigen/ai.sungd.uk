# -*- coding: utf-8 -*-
"""소식 후보 수집 — 지난 8일 동안 문턱을 넘은 글 중 아직 판단 안 한 것만 news_new.json 으로.
토큰 0. 판단은 judge.py(news_prompt.md), 쌓기는 save_news.py 가 한다.

문턱
  - Hacker News 300점 이상 (세 회사 이름이 제목이나 주소에 든 글)
  - 공식 도메인 글은 HN 100점 이상, 또는 공식 피드의 제품 글
  - 세 회사 밖 AI 글(Jev, DeepSeek, Mistral, Meta …)은 HN 500점 이상
  - Google 공식 블로그(Gemini, DeepMind)는 다 받는다. 제목으로 거르면 새 기능과 사용 팁까지 빠졌다. 출시 글이 아니면 바로 판단을 부르지 않는다
  - 긱뉴스에만 있는 AI 글은 20점 이상. 공식 도메인 글이면 점수를 안 본다
  - ElevenLabs 는 HN 점수가 안 나와 공식 블로그 글을 다 받는다(주인이 직접 고른 관심 회사).
    글 안 링크를 붙여 두면 판단이 그중 샘플 페이지를 demo 로 고른다
  - AI 비서 서비스(피클, Instinct, 뮤즈, 버드)는 공식 소식 창구가 없어 뉴스 검색에서 제목에 이름이 든 기사만, 한 번에 넷까지.
    같은 소식을 여러 매체가 쓰니 제목 낱말이 절반 넘게 겹치는 기사는 뺀다
  - claude.dev 블로그(Anthropic 엔지니어의 Claude Code 사용 글)도 점수와 상관없이 다 받는다
  - Claude Code 릴리스(GitHub releases)는 버전마다 하나. 본문이 곧 변경 목록이라 따로 안 받는다.
    거의 날마다 나와서 공식 발표처럼 바로 판단을 부르지 않고, 다른 소식과 같이(3시간 창) 간다
후보마다 본문을 r.jina.ai 로 받아 둔다 — 판단이 3줄 요약을 쓴다. openai.com 은 봇을 막고, github.com 은 jina 가 막혀 원 페이지를 푼다."""
import re, json, os, time, subprocess, datetime, urllib.parse, html
from email.utils import parsedate_to_datetime
from body import fetch, body, hn_item

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = int(time.time())
T0 = NOW - int(os.environ.get('NEWS_DAYS', 8)) * 86400  # 처음 채울 때만 넓힌다

def norm(u):
    u = re.sub(r'^https?://(www\.)?', '', u.strip()).rstrip('/')
    if 'ycombinator.com' in u: return u
    q = re.search(r'[?&]((?:v|id|p)=[^&#]+)', u)   # 유튜브, Qwen 블로그처럼 ? 뒤가 글 번호인 곳은 남긴다. 떼면 다른 글이 겹침으로 빠진다
    return u.split('?')[0].split('#')[0].rstrip('/') + ('?' + q.group(1) if q else '')   # 주소/?gift=… 는 / 까지 뗀다

def kst(ts): return datetime.datetime.fromtimestamp(ts, KST).strftime('%Y-%m-%d')
def dom(u): return re.sub(r'^www\.', '', u.split('/')[2]) if '://' in u else ''

AI = re.compile(r'openai|anthropic|claude|chatgpt|gemini|codex|deepmind|\bgpt|sora|antigravity|mythos|fable|\bopus\b|\bsonnet\b', re.I)
OFFICIAL = {'openai.com': 'OpenAI', 'developers.openai.com': 'OpenAI', 'help.openai.com': 'OpenAI', 'alignment.openai.com': 'OpenAI',
            'chatgpt.com': 'OpenAI', 'learn.chatgpt.com': 'OpenAI',
            'anthropic.com': 'Anthropic', 'claude.com': 'Anthropic', 'code.claude.com': 'Anthropic', 'support.claude.com': 'Anthropic',
            'platform.claude.com': 'Anthropic', 'claude.dev': 'Anthropic',
            'blog.google': 'Google', 'deepmind.google': 'Google', 'developers.googleblog.com': 'Google', 'gemini.google': 'Google'}
BUNDLE = re.compile(r'recap|everything we announced|announcements|devday|google i/o|code with claude|news we announced|총정리', re.I)

def company(title, url):
    d = dom(url)
    if d in OFFICIAL: return OFFICIAL[d]
    t = (title + ' ' + url).lower()
    for k, v in (('anthropic', 'Anthropic'), ('claude', 'Anthropic'), ('openai', 'OpenAI'), ('chatgpt', 'OpenAI'),
                 ('codex', 'OpenAI'), ('gpt', 'OpenAI'), ('gemini', 'Google'), ('deepmind', 'Google'), ('google', 'Google')):
        if k in t: return v
    return '기타'

state = json.load(open('news.json', encoding='utf-8')) if os.path.exists('news.json') else {'items': []}
judged = {k for i in state['items'] for k in (i['key'], i['key'].rstrip('/'))}   # 전에는 끝에 / 가 붙은 key 도 있었다
hns = {str(i['hn']) for i in state['items'] if i.get('hn')}
cand = {}

titles = {re.sub(r'\W+', ' ', i.get('title', '')).strip().lower() for i in state['items']}

def add(key, **kw):
    if key in judged or str(kw.get('hn')) in hns: return   # HN 은 운영자가 글의 주소를 바꾸기도 한다
    tk = re.sub(r'\W+', ' ', kw.get('title', '')).strip().lower()
    if key not in cand and tk in titles: return  # 같은 글이 다른 주소로(blog.google 과 deepmind.google)
    if key in cand:  # 같은 글이 HN 과 공식 피드에 다 있으면 하나로 — HN 점수와 댓글을 붙인다
        c = cand[key]
        if kw.get('pts', 0) > c['pts']: c.update(pts=kw['pts'], cmt=kw.get('cmt', 0), hn=kw.get('hn'))
        return
    titles.add(tk)
    cand[key] = dict(dict(hn=None, pts=0, cmt=0, src='', desc='', gn=None), key=key, **kw)

# ── Hacker News ──
for q in ['openai', 'anthropic', 'claude', 'chatgpt', 'gemini', 'codex', 'deepmind', 'gpt', 'opus', 'sonnet']:
    u = 'https://hn.algolia.com/api/v1/search?' + urllib.parse.urlencode({
        'query': q, 'tags': 'story', 'hitsPerPage': 200, 'restrictSearchableAttributes': 'title,url',
        'numericFilters': f'created_at_i>{T0},points>=100'})
    try: hits = json.loads(fetch(u))['hits']
    except Exception: hits = []
    for h in hits:
        url = h.get('url') or f"https://news.ycombinator.com/item?id={h['objectID']}"
        if not AI.search(h['title'] + ' ' + url): continue
        off = dom(url) in OFFICIAL
        if h['points'] < (100 if off else 300): continue
        add(norm(url), url=url, title=h['title'], co=company(h['title'], url), official=off, pts=h['points'],
            cmt=h.get('num_comments') or 0, hn=h['objectID'], date=kst(h['created_at_i']), src='hn')

# ── 세 회사 밖 AI 글: HN 500점 이상만 ──
OTHER = re.compile(r'\bAI\b|\bLLMs?\b|\bagents?\b|\bagentic\b|deepseek|qwen|mistral|llama|kimi|grok|\bxai\b|nvidia|cursor|copilot|'
                   r'vibe.cod|prompt|transformer|inference|hugging ?face|perplexity|\bMCP\b|\bmodels?\b|neural|reasoning', re.I)
for q in ['AI', 'LLM', 'agent', 'model', 'DeepSeek', 'Qwen', 'Mistral', 'Llama', 'Grok', 'Kimi', 'Cursor', 'Copilot',
          'Nvidia', 'MCP', 'Hugging Face', 'Perplexity', 'vibe coding', 'inference']:
    u = 'https://hn.algolia.com/api/v1/search?' + urllib.parse.urlencode({
        'query': q, 'tags': 'story', 'hitsPerPage': 200, 'restrictSearchableAttributes': 'title,url',
        'numericFilters': f'created_at_i>{T0},points>=500'})
    try: hits = json.loads(fetch(u))['hits']
    except Exception: hits = []
    for h in hits:
        url = h.get('url') or f"https://news.ycombinator.com/item?id={h['objectID']}"
        if AI.search(h['title'] + ' ' + url) or not OTHER.search(h['title'] + ' ' + url): continue
        add(norm(url), url=url, title=h['title'], co='기타', official=False, pts=h['points'],
            cmt=h.get('num_comments') or 0, hn=h['objectID'], date=kst(h['created_at_i']), src='hn')

# ── 공식 피드 ──
x = fetch('https://openai.com/news/rss.xml')
for it in re.findall(r'<item>(.*?)</item>', x, re.S):
    g = lambda p: (re.search(p, it, re.S) or [None, ''])[1]
    try: ts = int(parsedate_to_datetime(g(r'<pubDate>(.*?)</pubDate>')).timestamp())
    except Exception: continue
    if ts < T0: continue
    title, cat, desc = g(r'<title><!\[CDATA\[(.*?)\]\]>'), g(r'<category><!\[CDATA\[(.*?)\]\]>'), g(r'<description><!\[CDATA\[(.*?)\]\]>')
    if cat not in ('Product', 'API', 'Engineering') and not BUNDLE.search(title + ' ' + desc): continue
    url = g(r'<link>(.*?)</link>')
    add(norm(url), url=url, title=title, co='OpenAI', official=True, date=kst(ts), src='rss', desc=desc[:300])

G0 = NOW - int(os.environ.get('GOOGLE_DAYS') or 8) * 86400   # 빠진 글을 다시 채울 때만 넓힌다
GOOG = re.compile(r'^(Introducing|Announcing|Gemini \d|Let |The Gemini app|A new wave|Advancing)|now available|rolling out|we announced', re.I)
for f in ['https://deepmind.google/blog/rss.xml', 'https://blog.google/products/gemini/rss/']:
    for it in re.findall(r'<item>(.*?)</item>', fetch(f), re.S):
        t = re.search(r'<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>', it, re.S); l = re.search(r'<link>(.*?)</link>', it); d = re.search(r'<pubDate>(.*?)</pubDate>', it)
        if not (t and l and d): continue
        try: ts = int(parsedate_to_datetime(d.group(1)).timestamp())
        except Exception: continue
        title = html.unescape(t.group(1).strip())
        if ts < min(T0, G0): continue
        add(norm(l.group(1)), url=l.group(1).strip(), title=title, co='Google', official=True, date=kst(ts), src='rss' if GOOG.search(title) else 'goog')

x = fetch('https://www.anthropic.com/news')
for m in re.finditer(r'href="(/news/[a-z0-9-]+)".{0,1500}?([A-Z][a-z]{2} \d{1,2}, 20\d\d)', x, re.S):
    try: ts = int(datetime.datetime.strptime(m.group(2), '%b %d, %Y').replace(tzinfo=KST).timestamp())
    except ValueError: continue
    if ts < T0: continue
    url = 'https://www.anthropic.com' + m.group(1)
    if norm(url) in cand or norm(url) in judged: continue
    t = re.search(r'og:title" content="([^"]*)"', fetch(url))
    add(norm(url), url=url, title=html.unescape(t.group(1)) if t else m.group(1).split('/')[-1], co='Anthropic', official=True, date=kst(ts), src='news')

# ── Claude Code 릴리스: 버전마다 후보 하나, 본문은 변경 목록 그대로 ──
try: rel = json.loads(fetch('https://api.github.com/repos/anthropics/claude-code/releases?per_page=20'))
except Exception: rel = []
for r in rel if isinstance(rel, list) else []:
    try: ts = int(datetime.datetime.fromisoformat(r['published_at'].replace('Z', '+00:00')).timestamp())
    except Exception: continue
    if ts < T0 or r.get('draft') or r.get('prerelease'): continue
    url, v = r['html_url'], r['tag_name'].lstrip('v')
    add(norm(url), url=url, title=f'Claude Code {v}', co='Anthropic', official=True, date=kst(ts), src='cc',
        body=(r.get('body') or '')[:12000])

# ── 관심 블로그(ElevenLabs, claude.dev): 목록에서 최근 글만 골라 글 페이지에서 제목, 날짜, 글 안 링크를 받는다 ──
MEDIA = [('ElevenLabs', 'https://elevenlabs.io', '/blog', r'/blog/(?!category/|authors/)[a-z0-9-]+'),
         ('Anthropic', 'https://claude.dev', '/blog/', r'/blog/[a-z0-9-]+/'),
         ('Anthropic', 'https://claude.com', '/resources/articles', r'/resources/articles/[a-z0-9-]+')]   # Claude 제품 글(위젯, 기능 출시). anthropic.com/news 에는 안 올라온다
DATE = r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2},? 20\d\d'
def day(s):
    s = s.replace('.', '').replace(',', '')
    for f in ('%b %d %Y', '%B %d %Y'):
        try: return datetime.datetime.strptime(s, f).replace(tzinfo=KST).timestamp()
        except ValueError: pass
    return None
for co, host, path, pat in MEDIA:
    x = fetch(host + path)
    for p in list(dict.fromkeys(re.findall(r'href="(' + pat + r')"', x)))[:12]:
        url = host + p
        if norm(url) in cand or norm(url) in judged: continue
        d = re.search(DATE, x[x.index('"' + p + '"'):][:2500])  # 목록의 날짜는 거르기만 — 짝이 밀릴 수 있어 글 페이지 날짜를 쓴다
        if d and (day(d.group(0)) or NOW) < T0 - 7 * 86400: continue
        y = fetch(url)
        t = re.search(r'og:title" content="([^"]*)"', y); pd = re.search(r'(?:article:published_time" content="|"datePublished":")(\d{4}-\d\d-\d\d)', y)
        if not (t and pd) or pd.group(1) < kst(T0): continue
        a = re.search(r'<article.*?</article>', y, re.S)
        links = []
        for m in re.finditer(r'<a [^>]*href="([^"#]+)"[^>]*>(.*?)</a>', a.group(0) if a else y, re.S):
            lu, lt = m.group(1), html.unescape(re.sub(r'<[^>]+>', '', m.group(2))).strip()
            if lu.startswith('/'): lu = host + lu
            if lt and lu.startswith('http') and not re.search(r'sign-?up|login|/authors/|/category/|twitter|x\.com|linkedin', lu) and [lu, lt] not in links:
                links.append([lu, lt[:60]])
        dd = re.search(r'og:description" content="([^"]*)"', y)
        add(norm(url), url=url, title=re.sub(r'\s*/\s*claude\.dev Blog$', '', html.unescape(t.group(1))), co=co, official=True, date=pd.group(1), src='blog',
            desc=html.unescape(dd.group(1))[:300] if dd else '', links=links[:30],
            media=len(set(re.findall(r'[\w./:%-]+\.(?:mp4|webm|mov|mp3|wav|m4a)\b', y))))  # 글에 박힌 영상과 소리 수

# ── AI 비서 서비스: 빙 뉴스 검색(원문 주소를 바로 준다). 이름이 흔한 낱말이라 제목에 AI 도 있어야 받는다 ──
SVC = [('피클', r'피클|\bPickle\b'), ('Instinct', r'\bInstinct\b|인스팅트'), ('뮤즈', r'뮤즈|\bMuse\b'), ('버드', r'버드')]
svc = {}
for q, mkt in [('피클 AI 에이전트', 'ko-KR'), ('Instinct AI assistant Noah Shinn', 'en-US')]:
    x = fetch('https://www.bing.com/news/search?' + urllib.parse.urlencode({'q': q, 'format': 'rss', 'mkt': mkt, 'qft': 'sortbydate="1"'}))
    for it in re.findall(r'<item>(.*?)</item>', x, re.S):
        g = lambda p: html.unescape((re.search(p, it, re.S) or [None, ''])[1]).strip()
        try: ts = int(parsedate_to_datetime(g(r'<pubDate>(.*?)</pubDate>')).timestamp())
        except Exception: continue
        title, link = g(r'<title>(.*?)</title>'), g(r'<link>(.*?)</link>')
        url = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get('url', [link])[0]
        co = next((n for n, p in SVC if re.search(p, title, re.I)), None)
        if ts < T0 or not co or not re.search(r'AI|에이전트|비서', title) or 'msn.com' in url: continue  # msn 은 본문이 안 온다
        # 국내 기사는 기사 번호가 ? 뒤에 있어 주소를 통째로 key 로 쓴다
        svc[re.sub(r'^https?://(www\.|m\.)?', '', url)] = dict(url=url, title=title, co=co, official=False, date=kst(ts), src='svc', desc=g(r'<description>(.*?)</description>')[:300])
# 같은 소식을 여러 매체가 쓴다 — 지난 3일에 가른 기사나 이번 후보와 제목 낱말이 절반 넘게 겹치면 뺀다
words = lambda t: {w for w in re.findall(r'\w+', t.lower()) if len(w) > 1}
seen = [words(i['title']) for i in state['items'] if i.get('co') in dict(SVC) and i.get('date', '') >= kst(NOW - 3 * 86400)]
def dup(t): w = words(t); return any(len(w & s) / max(1, len(w | s)) >= .5 for s in seen)
picked = 0
for k, v in sorted(((k, v) for k, v in svc.items() if k not in judged), key=lambda x: x[1]['date'], reverse=True):
    if picked == 4: break
    if dup(v['title']): continue
    seen.append(words(v['title'])); add(k, **v); picked += 1

# ── 긱뉴스: 한국어 제목과 요약을 붙이고, 긱뉴스에만 있는 글도 줍는다 ──
R = (r"<a href='([^']+)' rel='nofollow' id='tr\d+' class='topic-title-link'><h2 class='topic-title-heading'>(.*?)</h2>"
     r".*?<a href='topic\?id=(\d+)' class='c99 breakall'>(.*?)</a>.*?<span id='tp\d+'>(\d+)</span> points.*?data-date=\"([\d-]+)\"")
gn = {}
for p in (1, 2, 3, 4, 5):
    rows = re.findall(R, fetch(f'https://news.hada.io/?page={p}'), re.S)
    for url, title, tid, desc, pts, date in rows:
        if url.startswith('http'):
            gn[norm(url)] = dict(tid=tid, title=html.unescape(title), desc=html.unescape(re.sub('<[^>]+>', '', desc)), pts=int(pts), date=date, url=url)
    if not rows or rows[-1][5] < kst(T0): break
    time.sleep(0.4)
GNAI = re.compile(AI.pattern + r'|에이전트|agent|llm|\bAI\b|AI', re.I)
for k, g in gn.items():
    if k in judged: continue
    if k in cand: cand[k]['gn'] = g; continue
    off = dom(g['url']) in OFFICIAL
    if (off or g['pts'] >= 20) and g['date'] >= kst(T0) and GNAI.search(g['title'] + ' ' + g['desc'][:80]):
        h = hn_item(g['url'])   # Ask HN 이 긱뉴스로 먼저 들어오면 점수와 댓글을 HN 에서 붙인다
        add(k, url=g['url'], title=g['title'], co=company(g['title'], g['url']) if off else '기타', official=off, date=g['date'], src='gn', **(dict(hn=str(h['id']), pts=h.get('score', 0), cmt=h.get('descendants', 0)) if h.get('id') else {}))
        if k in cand: cand[k]['gn'] = g

# ── 본문을 받아 둔다 — 묶음 글은 안의 발표를 세고, 나머지는 3줄 요약을 쓴다 ──
new = sorted(cand.values(), key=lambda c: (-c['pts'], c['date']))
# 판단(judge.py)은 3시간에 한 번 — 공식 발표나 1000점 넘는 글이 오면 바로
big = any((c['official'] and c['src'] not in ('cc', 'goog', 'gn')) or c['pts'] >= 1000 for c in new)
if new and not big and NOW - state.get('judged_at', 0) < 3 * 3600:
    print(f'소식 후보 {len(new)}개 — 3시간 안에 판단했으니 다음에'); new = []
# 비서 서비스 기사만 있으면 하루에 한 번 — 다른 소식을 판단할 때 얹혀 간다
if new and all(c['src'] == 'svc' for c in new) and NOW - state.get('judged_at', 0) < 24 * 3600:
    print(f'비서 서비스 기사 {len(new)}개뿐 — 다른 소식과 같이'); new = []
for c in new:  # 본문은 이번에 판단할 후보만 받는다
    c['bundle'] = bool(c['official'] and BUNDLE.search(c['title'] + ' ' + c.get('desc', '')))
    if c.get('body'): continue  # 릴리스는 이미 받았다
    # 묶음은 받을 때마다 길이가 달라 넉넉히. 공식 글이 아니면 앞 6천 자, 비서 기사는 3천 자로 요약한다
    c['body'] = body(c['url'])[:60000 if c['bundle'] else 12000 if c['official'] else 3000 if c['src'] == 'svc' else 6000]
json.dump(new, open('news_new.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
gh = os.environ.get('GITHUB_OUTPUT')
if gh: open(gh, 'a').write(f'news_has_new={"true" if new else "false"}\n')
print(f'소식 후보 {len(new)}개' + (': ' + ', '.join(c['title'][:30] for c in new[:8]) if new else ''))
