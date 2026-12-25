"""한 번 쓰고 지운다 — 비용을 줄인 판(compare/scripts)이 지금 결과와 같은지 이미 가른 소식으로 견준다. 저장소에는 아무것도 안 쓴다."""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
os.chdir('compare'); sys.path.insert(0, 'scripts')
import judge
full = json.load(open('../news.json', encoding='utf-8'))['items']
os.makedirs('out', exist_ok=True)
D = lambda p, x: json.dump(x, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
NEWS = ['openai.com/index/surprising-agent', 'openai/codex/issues/70477', 'reddit.com/r/codex/s/Tgrc4', 'platform.kimi.ai/docs/guide/kimi-k3-2', 'micjm.com/blog/opus-5.6',
        'devin.ai/blog/neon', 'anthropic.com/claude-opus-5-6', 'claude.com/changelog/claude-opus-5-6', 'vectorwire.ai', 'crowdfundinsider.com/2026/12/331730', 'sentv.co.kr',
        'claude-code/releases/tag/v2.1.353', 'a16z.news/p/big-ideas-2027', 'openai.com/index/gpt-ada-physics']
TALK = ['Claude 5.6 — JSON', 'Cloudflare — LLM', 'OpenRouter Verified', '오픈소스 AI 진영', 'Tell HN — Claude 가']
OFF = re.compile(r'openai\.com|anthropic\.com|claude\.com')


def curl(u): return subprocess.run(['curl', '-sL', '--max-time', '60', '-A', 'Mozilla/5.0', u], capture_output=True, text=True).stdout


def cand(i):
    u, cc, off = i['url'], 'claude-code/releases' in i['url'], bool(OFF.search(i['url']))
    if cc: b = json.loads(curl('https://api.github.com/repos/anthropics/claude-code/releases/tags/' + u.split('/')[-1])).get('body', '')
    elif '/issues/' in u: b = json.loads(curl(u.replace('github.com', 'api.github.com/repos'))).get('body') or ''
    else: b = re.sub(r'\]\(https?://[^)]*\.(?:png|jpe?g|webp|gif)[^)]*\)', ']', curl('https://r.jina.ai/' + u))
    svc = i['co'] in ('피클', 'Instinct')
    return dict(key=i['key'], url=u, title=i.get('title') or '', co=i['co'], official=off or cc, pts=i.get('pts', 0), hn=i.get('hn'), date=i['date'],
                src='cc' if cc else 'svc' if svc else 'hn', bundle=False, body=b[:12000 if off or cc else 3000 if svc else 6000])


pick = [next(i for i in full if n in i['key']) for n in NEWS]
with ThreadPoolExecutor(5) as ex: new = list(ex.map(cand, pick))
print('본문 길이', [len(c['body']) for c in new])
D('news_new.json', new); D('out/news_new.json', new)
D('news.json', {'items': [i for i in full if i['key'] not in {c['key'] for c in new}]})
D('out/news_judged.json', judge.ask('news'))

tools = json.load(open('../tools.json', encoding='utf-8'))['items']
rate = [dict(key=i['key'], kind='tool', tool=i['tool'], ver=i['ver'], en=i['en']) for i in ([t for t in tools if t.get('same')][:3] + [t for t in tools if t.get('imp') and not t.get('same')][:5])]
rate2 = [dict(key=i['key'], kind='news', co=i['co'], group=i['group'], line=i['line'], note=i.get('note', ''), s=i.get('s', [])[:2]) for i in full if i.get('imp')][:12]
D('news.json', {'items': full})
for n, r in (('tool', rate), ('news', rate2)):
    D('rate_new.json', r); D(f'out/rate_{n}.json', judge.ask('rate'))

t = [next(i for i in full if i['line'].startswith(n)) for n in TALK]
D('out/site_talk.json', {i['key']: i['talk'] for i in t})
D('news.json', {'items': [{k: v for k, v in i.items() if k != 'talk'} for i in t]})
subprocess.run([sys.executable, 'scripts/hn_talk.py'], env={**os.environ, 'TALK_DAYS': '60', 'TALK_MAX': '0'}, check=True)
D('out/talk_new.json', json.load(open('talk_new.json', encoding='utf-8'))); D('out/talk_judged.json', judge.ask('talk'))
