// 소식에서 본 것으로 체크한 글 — 기기가 달라도 이어지게 글 key 만 Durable Object 하나에 둔다. 쓰는 곳은 index.html 의 소식 체크 칸.
// 나중에 읽으려고 담은 글(later)도 여기 둔다. 글 하나는 본 글이거나 담은 글이거나 둘 다 아니다.
// POST {v: 2, on: [체크한 key], off: [푼 key], keep: [담은 key], at: 담은 때, drop: [뺀 key]} 를 보내면 바꾼 뒤 {seen: [key], later: [[key, 담은 때]]} 를 돌려준다.
// 다 빼고 보내면 읽기만 된다. v 가 없으면(옛 페이지) seen 만 배열로 돌려준다.
//
// 문은 주인 표시(sd_owner 쿠키, .sungd.uk 에 심긴다)뿐이라 비밀이 아니다. 여기엔 공개된 글의 key 말고 아무것도 두지 않는다.
import { DurableObject } from 'cloudflare:workers'

const SITE = 'https://ai.sungd.uk', MAX = 3000   // 소식은 6주치라 수백 개면 넉넉하다. 넘치면 오래된 체크부터 지운다

export class Seen extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env)
    this.sql = ctx.storage.sql
    this.sql.exec('CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, at INTEGER)')
    this.sql.exec('CREATE TABLE IF NOT EXISTS later (key TEXT PRIMARY KEY, at INTEGER)')
  }
  save(on, off, keep, drop, at) {
    const del = (t, ks) => { for (const k of ks) this.sql.exec(`DELETE FROM ${t} WHERE key = ?`, k) }
    const add = (t, ks, at) => {
      for (const k of ks) this.sql.exec(`INSERT OR IGNORE INTO ${t} VALUES (?, ?)`, k, at)
      if (ks.length) this.sql.exec(`DELETE FROM ${t} WHERE key IN (SELECT key FROM ${t} ORDER BY at DESC LIMIT -1 OFFSET ?)`, MAX)
    }
    del('seen', [...off, ...keep]); del('later', [...drop, ...on])
    add('seen', on, Date.now()); add('later', keep, at)
    return {seen: this.sql.exec('SELECT key FROM seen').toArray().map(r => r.key), later: this.sql.exec('SELECT key, at FROM later').toArray().map(r => [r.key, r.at])}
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
    const now = Date.now(), at = Number.isInteger(b.at) && b.at > 0 && b.at < now ? b.at : now
    const v = await env.SEEN.getByName('me').save(keys(b.on), keys(b.off), keys(b.keep), keys(b.drop), at)
    return Response.json(b.v === 2 ? v : v.seen, {headers: head})
  }
}
