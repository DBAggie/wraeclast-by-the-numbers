// Stores submitted characters and serves them, and notes the Steam player count of both games every 15 minutes. Every record is rebuilt here by check(), so nothing outside its lists is stored, whatever is sent.
import { terms, check, print } from "../../assets/character.js";
import poe1 from "../../data/characters/terms-poe1.json";
import poe2 from "../../data/characters/terms-poe2.json";
import leagues from "../../data/characters/leagues.json";
const T = { poe1: terms(JSON.parse(poe1)), poe2: terms(JSON.parse(poe2)) }, LEAGUES = JSON.parse(leagues);

const TABLES = [
  "CREATE TABLE IF NOT EXISTS characters (id TEXT PRIMARY KEY, week TEXT NOT NULL, game TEXT NOT NULL, league TEXT NOT NULL, class TEXT NOT NULL, ascendancy TEXT NOT NULL, print TEXT NOT NULL UNIQUE, code TEXT NOT NULL UNIQUE, data TEXT NOT NULL) WITHOUT ROWID",
  "CREATE INDEX IF NOT EXISTS by_league ON characters (game, league, id)", "CREATE INDEX IF NOT EXISTS by_class ON characters (game, class, id)", "CREATE INDEX IF NOT EXISTS by_ascendancy ON characters (game, ascendancy, id)",
  "CREATE TABLE IF NOT EXISTS notes (name TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID",
  "CREATE TABLE IF NOT EXISTS steam_players (time TEXT, game TEXT, players INTEGER NOT NULL, PRIMARY KEY (time, game)) WITHOUT ROWID",
  "CREATE TABLE IF NOT EXISTS steam_daily (date TEXT, game TEXT, kind TEXT, value TEXT NOT NULL, PRIMARY KEY (date, game, kind)) WITHOUT ROWID"];
let ready; const db = env => (ready ??= env.DB.batch(TABLES.map(s => env.DB.prepare(s))).catch(e => { ready = null; throw e; })).then(() => env.DB);

// While the database is small, the counts are made fresh after every change
const recount = D => D.prepare("DELETE FROM notes WHERE name = 'stats' AND (SELECT CAST(value AS INTEGER) FROM notes WHERE name = 'total') < 500");
const ABC = "23456789abcdefghjkmnpqrstuvwxyz", random = n => { let s = ""; while (s.length < n) for (const b of crypto.getRandomValues(new Uint8Array(n * 2))) if (b < 248 && s.length < n) s += ABC[b % 31]; return s; };
const sha = async s => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)))].map(b => b.toString(16).padStart(2, "0")).join("");
const monday = () => { const d = new Date(); d.setUTCDate(d.getUTCDate() - (d.getUTCDay() + 6) % 7); return d.toISOString().slice(0, 10); };            // only the week is kept
const cleanCode = s => String(s || "").toLowerCase().replace(/[^a-z0-9]/g, "").slice(0, 40);
class Stop extends Error { constructor(status, message, more) { super(message); this.status = status; this.more = more; } }

async function body(req) {
  if (+(req.headers.get("content-length") || 0) > 200000) throw new Stop(413, "Too large.");
  const s = await req.text(); if (s.length > 200000) throw new Stop(413, "Too large.");
  try { const j = JSON.parse(s); if (j && typeof j === "object") return j; } catch { } throw new Stop(400, "This isn't valid JSON.");
}

const sites = env => env.SITE.split(" ");   // the addresses that may send characters, with a space between them

// Asks Cloudflare Turnstile if a person sent the form. The visitor's address is not passed on. If in doubt, the answer is no
async function person(token, env) {
  if (typeof token !== "string" || !token || token.length > 2048) throw new Stop(403, "We couldn't check that you're a person. Reload the page and try again.");
  let r; try { const x = await fetch(env.TURNSTILE_URL || "https://challenges.cloudflare.com/turnstile/v0/siteverify", { method: "POST", body: new URLSearchParams({ secret: env.TURNSTILE_SECRET, response: token }), signal: AbortSignal.timeout(10000) }); if (!x.ok) throw 0; r = await x.json(); }
  catch { throw new Stop(503, "The check that you're a person isn't working right now. Please try again later."); }
  if (r.success !== true || r.action !== "character" || !sites(env).some(s => new URL(s).hostname === r.hostname)) throw new Stop(403, "We couldn't confirm that you're a person. Please try again.");
}

async function add(req, env) {
  const b = await body(req); if (b.consent !== true) throw new Stop(400, "Please agree to the terms first.");
  const game = b.character?.game; if (!Object.hasOwn(T, game)) throw new Stop(400, "Unknown game.");
  const { record, errors } = check(b.character, T[game], LEAGUES); if (errors.length) throw new Stop(422, errors[0], { errors });
  await person(b.person, env);
  const D = await db(env), now = new Date().toISOString(), day = "day " + now.slice(0, 10), hour = "hour " + now.slice(0, 13), old = b.replace ? await sha(cleanCode(b.replace)) : null;
  const [n, same, mine] = (await D.batch([
    D.prepare("SELECT name, value FROM notes WHERE name IN ('total', ?, ?)").bind(day, hour), D.prepare("SELECT code FROM characters WHERE print = ?").bind(await sha(print(record))), D.prepare("SELECT id FROM characters WHERE code = ?").bind(old || "-")])).map(r => r.results);
  const note = k => +(n.find(x => x.name === k)?.value || 0);
  if (old && !mine.length) throw new Stop(404, "We don't know that code. Check it, or leave it empty to add a new entry.");
  if (same.length && same[0].code !== old) throw new Stop(409, "This exact character is already in the database.");
  if (note(day) >= +env.MAX_PER_DAY) throw new Stop(503, "We have reached today's limit. Please try again tomorrow.");
  if (note(hour) >= +env.MAX_PER_HOUR) throw new Stop(503, "Many players are adding characters right now. Please try again in an hour.");
  if (!old && note("total") >= +env.MAX_CHARACTERS) throw new Stop(503, "The database is full for now.");
  const id = random(10), code = random(20), week = monday(), up = "INSERT INTO notes (name, value) VALUES (?, '1') ON CONFLICT (name) DO UPDATE SET value = value + 1";
  await D.batch([...(old ? [D.prepare("DELETE FROM characters WHERE code = ?").bind(old)] : [D.prepare(up).bind("total")]), D.prepare(up).bind(day), D.prepare(up).bind(hour), D.prepare("DELETE FROM notes WHERE (name LIKE 'day %' OR name LIKE 'hour %') AND name NOT IN (?, ?)").bind(day, hour),
    D.prepare("INSERT INTO characters VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)").bind(id, week, game, record.league, record.class, record.ascendancy || "", await sha(print(record)), await sha(code), JSON.stringify({ id, week, ...record })), recount(D)]);
  return [{ id, delete_code: code.match(/.{5}/g).join("-") }, 201];
}

async function remove(req, env) {
  const c = cleanCode((await body(req)).code); if (c.length !== 20) throw new Stop(400, "A delete code has 20 letters and digits.");
  const D = await db(env), r = await D.prepare("DELETE FROM characters WHERE code = ? RETURNING id").bind(await sha(c)).all(); if (!r.results.length) throw new Stop(404, "No character has that code. It may already be deleted.");
  await D.batch([D.prepare("UPDATE notes SET value = value - 1 WHERE name = 'total'"), recount(D)]); return [{ deleted: r.results[0].id }];
}

async function list(q, env) {
  const D = await db(env), limit = Math.min(40, Math.max(1, parseInt(q.get("limit")) || 20)), after = (q.get("after") || "").slice(0, 20), game = q.get("game"), by = ["league", "class", "ascendancy"].filter(k => q.get(k));
  if (game && !Object.hasOwn(T, game)) throw new Stop(400, "game must be poe1 or poe2."); if (by.length > 1 || by.length && !game) throw new Stop(400, "Give game and at most one of league, class or ascendancy. For more, use the full download.");
  const where = ["id > ?"], v = [after]; if (by.length) { where.unshift("game = ?", by[0] + " = ?"); v.unshift(game, q.get(by[0])); } else if (game) { const c = Object.keys(T[game].classes); where.unshift("game = ?", `class IN (${c.map(() => "?")})`); v.unshift(game, ...c); }
  const r = (await D.prepare(`SELECT id, data FROM characters WHERE ${where.join(" AND ")} ORDER BY id LIMIT ?`).bind(...v, limit).all()).results;
  return `{"next":${r.length === limit ? JSON.stringify(r.at(-1).id) : "null"},"characters":[${r.map(x => x.data).join(",")}]}`;          // the stored text as it is, to save work
}

async function players(q, env) {          // the newest reading first
  const days = Math.min(31, Math.max(1, parseInt(q.get("days")) || 1)), from = new Date(Date.now() - days * 864e5).toISOString().slice(0, 16) + "Z";
  return [{ about: "People playing on Steam at that moment (UTC), from Steam's own count. Steam only.", players: (await (await db(env)).prepare("SELECT time, game, players FROM steam_players WHERE time >= ? ORDER BY time DESC, game").bind(from).all()).results }];
}
const STEAM = { poe1: 238960, poe2: 2694490 };
async function record(env, when) {          // a reading that fails is left out, never guessed
  const time = new Date(Math.round(when / 9e5) * 9e5).toISOString().slice(0, 16) + "Z", rows = [];
  for (const [game, id] of Object.entries(STEAM)) for (let n = 0; n < 3; n++) try {
    const j = await (await fetch(`https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid=${id}`, { signal: AbortSignal.timeout(10000) })).json(), x = j?.response; if (x?.result !== 1 || !(x.player_count > 0)) throw 0;
    rows.push([time, game, x.player_count]); break;
  } catch { await new Promise(r => setTimeout(r, 3000)); }
  const D = await db(env); if (rows.length) await D.batch(rows.map(r => D.prepare("INSERT OR IGNORE INTO steam_players VALUES (?, ?, ?)").bind(...r)));
}

// Once a day: how many of Steam's players have each achievement, and the reviews of the last 30 days. Steam shows no older days, so they are lost if nobody saves them
async function daily(env, when) {
  const D = await db(env), date = new Date(when).toISOString().slice(0, 10), have = (await D.prepare("SELECT game FROM steam_daily WHERE date = ? AND kind = 'achievements'").bind(date).all()).results.map(x => x.game), put = [];
  const get = async u => { const x = await fetch(u, { signal: AbortSignal.timeout(10000) }); if (!x.ok) throw 0; return x.json(); };
  for (const [game, id] of Object.entries(STEAM)) if (!have.includes(game)) {
    try { const a = (await get(`https://api.steampowered.com/ISteamUserStats/GetGlobalAchievementPercentagesForApp/v2/?gameid=${id}`)).achievementpercentages.achievements; if (a.length) put.push([date, game, "achievements", JSON.stringify(Object.fromEntries(a.map(x => [x.name, +x.percent])))]); } catch { }
    try { for (const x of (await get(`https://store.steampowered.com/appreviewhistogram/${id}?l=english`)).results.recent) { const d = new Date(x.date * 1000).toISOString().slice(0, 10); if (d < date) put.push([d, game, "reviews", JSON.stringify({ up: x.recommendations_up, down: x.recommendations_down })]); } } catch { }
  }
  if (put.length) await D.batch(put.map(r => D.prepare("INSERT OR REPLACE INTO steam_daily VALUES (?, ?, ?, ?)").bind(...r)));
}
async function steam(q, env) {
  const days = Math.min(92, Math.max(1, parseInt(q.get("days")) || 7)), from = new Date(Date.now() - days * 864e5).toISOString().slice(0, 10);
  const r = (await (await db(env)).prepare("SELECT * FROM steam_daily WHERE date >= ? ORDER BY date DESC, game, kind").bind(from).all()).results;
  return [{ about: "From Steam, saved once a day (UTC). achievements: percent of Steam's players who have each one. reviews: recommended and not recommended, written that day.", days: r.map(x => ({ date: x.date, game: x.game, [x.kind]: JSON.parse(x.value) })) }];
}

async function stats(env) {          // counted once a minute while small, then once an hour, because every row read counts towards the free limit
  const D = await db(env), k = (await D.prepare("SELECT value FROM notes WHERE name = 'stats'").first())?.value, s = k && JSON.parse(k); if (s && Date.now() - s.at < (s.stats.total < 500 ? 6e4 : 36e5)) return [s.stats];
  const r = (await D.prepare("SELECT game, league, class, ascendancy, COUNT(*) AS n FROM characters GROUP BY game, league, class, ascendancy").all()).results, out = { total: r.reduce((a, x) => a + x.n, 0), counts: r };
  await D.prepare("INSERT OR REPLACE INTO notes VALUES ('stats', ?)").bind(JSON.stringify({ at: Date.now(), stats: out })).run(); return [out];
}

const HOME = { name: "Wraeclast by the numbers: submitted characters", about: "https://wraeclastbythenumbers.com/characters.html", download: "https://github.com/DBAggie/wraeclast-by-the-numbers/tree/characters", limits: "60 requests a minute. For everything at once, use the download.",
  read: ["/v1/stats", "/v1/players?days=1", "/v1/steam?days=7", "/v1/characters?game=poe2&ascendancy=Deadeye&limit=20&after=ID", "/v1/characters/ID"] };

async function route(req, env) {
  const u = new URL(req.url), p = u.pathname.replace(/\/+$/, "") || "/", post = req.method === "POST"; if (!post && req.method !== "GET" && req.method !== "HEAD") throw new Stop(405, "Use GET or POST.");
  if (post && !sites(env).includes(req.headers.get("origin"))) throw new Stop(403, "Characters can only be added or deleted on the site.");
  const who = req.headers.get("cf-connecting-ip") || "local"; if (!(await env[post ? "WRITES" : "READS"].limit({ key: who })).success) throw new Stop(429, "Too many requests. Wait a minute and try again.");
  if (post) return p === "/v1/characters" ? add(req, env) : p === "/v1/delete" ? remove(req, env) : Promise.reject(new Stop(404, "Not found."));
  if (p === "/") return [HOME]; if (p === "/v1/stats") return stats(env); if (p === "/v1/players") return players(u.searchParams, env); if (p === "/v1/steam") return steam(u.searchParams, env); if (p === "/v1/characters") return [await list(u.searchParams, env)];
  const m = /^\/v1\/characters\/([a-z0-9]{10})$/.exec(p); if (m) { const r = await (await db(env)).prepare("SELECT data FROM characters WHERE id = ?").bind(m[1]).first(); if (r) return [r.data]; }
  throw new Stop(404, "Not found.");
}

// Answers are kept by Cloudflare for a minute. A new or deleted character clears them at once
const clear = ctx => ctx.cache?.purge({ tags: ["characters"] }).catch(() => { });

export default {
  scheduled: async (e, env) => { await record(env, e.scheduledTime); await daily(env, e.scheduledTime); },
  async fetch(req, env, ctx) {
    const h = { "access-control-allow-origin": "*", "content-type": "application/json; charset=utf-8", "x-content-type-options": "nosniff", "cache-control": "no-store" };
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: { ...h, "access-control-allow-methods": "GET, POST", "access-control-allow-headers": "content-type", "access-control-max-age": "86400" } });
    try {
      const [x, status = 200] = await route(req, env); if (req.method === "POST") await clear(ctx); else { h["cache-control"] = "no-cache"; h["cloudflare-cdn-cache-control"] = "public, max-age=60"; h["cache-tag"] = "characters"; }
      return new Response(req.method === "HEAD" ? null : typeof x === "string" ? x : JSON.stringify(x), { status, headers: h });
    }
    catch (e) { const s = e instanceof Stop ? e.status : 500; return new Response(JSON.stringify({ error: s === 500 ? "Something went wrong on our side. Please try again later." : e.message, ...e.more }), { status: s, headers: { ...h, ...(s === 429 ? { "retry-after": "60" } : {}) } }); }
  }
};
