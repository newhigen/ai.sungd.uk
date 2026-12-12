// 소식을 어디까지 봤는지 — 기기가 달라도 이어지게 숫자 하나(본 소식 자료의 judged_at, 초)만 KV 에 둔다.
// POST 로 본 숫자를 보내면 지난번 숫자를 돌려주고 새것으로 바꾼다. 1을 보내면 읽기만 된다. 쓰는 곳은 index.html 의 「모두 봤어요」.
//
// 문은 주인 표시(sd_owner 쿠키, .sungd.uk 에 심긴다)뿐이라 비밀이 아니다. 여기엔 시각 말고 아무것도 두지 않는다.
const SITE = 'https://ai.sungd.uk', STEP = 600   // 10분 넘게 늘 때만 쓴다 — 누가 두드려도 하루 144번이라 무료 한도(1,000번) 안이다

export default {
  async fetch(req, env) {
    const head = {'Access-Control-Allow-Origin': SITE, 'Access-Control-Allow-Credentials': 'true', 'Cache-Control': 'no-store', 'Vary': 'Origin'}
    const owner = /(?:^|;\s*)sd_owner=1(?:;|$)/.test(req.headers.get('Cookie') || '')
    if (req.method !== 'POST' || req.headers.get('Origin') !== SITE || !owner) return new Response('', {status: 404, headers: head})
    const now = Number(await req.text()), last = Number(await env.SEEN.get('last')) || 0
    if (Number.isInteger(now) && now >= last + STEP && now <= Date.now() / 1000 + 60) await env.SEEN.put('last', String(now))
    return new Response(String(last), {headers: head})
  }
}
