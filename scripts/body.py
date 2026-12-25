# -*- coding: utf-8 -*-
"""원문 글 받기. collect_news.py(새 소식)와 fill_sum.py(빈 요약 채우기)가 쓴다. 토큰 0."""
import html, json, re, subprocess

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/140 Safari/537.36'
HN = re.compile(r'news\.ycombinator\.com/item\?id=(\d+)')
# 글 대신 온 안내 화면(로그인, 스크립트 켜기, 막힘)
WALL = re.compile(r'AbuseAlleviationError|enable (?:JS|JavaScript)|Enable JavaScript|blocked by network security|requiring CAPTCHA|returned error [45]|not a bot|Something went wrong', re.I)


def fetch(u, t=20):
    try: return subprocess.run(['curl', '-sL', '--compressed', '--max-time', str(t), '-A', UA, u], capture_output=True, encoding='utf-8', errors='replace', timeout=t + 5).stdout or ''
    except Exception: return ''


def load(u):
    try: return json.loads(fetch(u)) or {}
    except ValueError: return {}


def hn_item(u):
    """주소가 HN 글이면 그 글(점수, 댓글 수, 본문), 아니면 {}"""
    m = HN.search(u or '')
    return load(f'https://hacker-news.firebaseio.com/v0/item/{m.group(1)}.json') if m else {}


def plain(x):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<(script|style)[^>]*>.*?</\1>', '', x or '', flags=re.S)))).strip()


def body(u):
    if HN.search(u): return plain(hn_item(u).get('text'))   # Ask HN 처럼 HN 에 바로 쓴 글
    if re.search(r'//(?:www\.)?(?:x|twitter)\.com/', u):
        return plain(load('https://publish.twitter.com/oembed?omit_script=1&url=' + re.sub(r'//(www\.)?x\.com', '//twitter.com', u.split('#')[0])).get('html'))
    b = fetch('https://r.jina.ai/' + u, 60)
    if len(b) < 800 or WALL.search(b[:600]):  # jina 가 막힌 곳(github.com 등)은 원 페이지의 글만
        x = fetch(u)
        m = next(filter(None, (re.search(rf'<{t}[ >].*?</{t}>', x, re.S) for t in ('article', 'main', 'body'))), None)
        p = plain(m.group(0)) if m else ''
        b = p if len(p) > 200 or WALL.search(b[:600]) else b
    if len(b) < 1500 and WALL.search(b): return ''
    return re.sub(r'\]\(https?://[^)]*\.(?:png|jpe?g|webp|gif)[^)]*\)', ']', b)  # 이미지 주소는 걷어 낸다(설명만 남게)
