// 소식에서 본 것으로 체크한 글 — 기기가 달라도 이어지게 글 key 만 Durable Object 하나에 둔다. 쓰는 곳은 index.html 의 소식 체크 칸.
// POST {on: [체크한 key], off: [푼 key]} 를 보내면 바꾼 뒤 체크된 key 를 모두 돌려준다. {} 를 보내면 읽기만 된다.
//
// 문은 주인 표시(sd_owner 쿠키, .sungd.uk 에 심긴다)뿐이라 비밀이 아니다. 여기엔 공개된 글의 key 말고 아무것도 두지 않는다.
import { DurableObject } from 'cloudflare:workers'

const SITE = 'https://ai.sungd.uk', MAX = 3000   // 소식은 6주치라 수백 개면 넉넉하다. 넘치면 오래된 체크부터 지운다

export class Seen extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env)
    this.sql = ctx.storage.sql
    this.sql.exec('CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, at INTEGER)')
  }
  save(on, off) {
    for (const k of off) this.sql.exec('DELETE FROM seen WHERE key = ?', k)
    for (const k of on) this.sql.exec('INSERT OR IGNORE INTO seen VALUES (?, ?)', k, Date.now())
    if (on.length) this.sql.exec('DELETE FROM seen WHERE key IN (SELECT key FROM seen ORDER BY at DESC LIMIT -1 OFFSET ?)', MAX)
    return this.sql.exec('SELECT key FROM seen').toArray().map(r => r.key)
  }
}

const keys = v => Array.isArray(v) ? v.filter(k => typeof k === 'string' && k && k.length <= 300).slice(0, 500) : []

export default {
  async fetch(req, env) {
    const head = {'Access-Control-Allow-Origin': SITE, 'Access-Control-Allow-Credentials': 'true', 'Cache-Control': 'no-store', 'Vary': 'Origin'}
    const owner = /(?:^|;\s*)sd_owner=1(?:;|$)/.test(req.headers.get('Cookie') || '')
    if (req.method !== 'POST' || req.headers.get('Origin') !== SITE || !owner) return new Response('', {status: 404, headers: head})
    const b = await req.json().catch(() => null)
    if (!b || typeof b !== 'object') return new Response('', {status: 400, headers: head})
    return Response.json(await env.SEEN.getByName('me').save(keys(b.on), keys(b.off)), {headers: head})
  }
}
