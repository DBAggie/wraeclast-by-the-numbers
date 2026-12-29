// The page where players add a character. Reading the code happens here, in the browser. Only the cleaned record is sent.
import { decode, gameOf, terms, read, check, MIN_LEVEL } from "./character.js";
const $ = id => document.getElementById(id), V = new URL(import.meta.url).search, FULL = { poe1: "Path of Exile", poe2: "Path of Exile 2" };
const json = u => fetch(u + V).then(r => { if (!r.ok) throw new Error("The page could not load its word lists. Check your connection and try again."); return r.json(); });
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const many = (n, one, more = one + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? one : more}`;
const say = (id, text, bad) => { const e = $(id); e.textContent = text; e.classList.toggle("bad", !!bad); };
let API = "", LEAGUES, raw, T, clean; const words = {};
const start = Promise.all([json("data/characters/api.json"), json("data/characters/leagues.json")]).then(([a, l]) => { API = a.url.replace(/\/$/, ""); LEAGUES = l; $("closed").hidden = !!API; if (API) count(); });
start.catch(e => say("read-msg", e.message, true));

async function call(path, body) {
  let r; try { r = await fetch(API + path, body && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }); } catch { throw new Error("The server can't be reached. Check your connection and try again."); }
  const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || "Something went wrong. Please try again later."); return j;
}
// Cloudflare Turnstile checks in the background that a person sends the form. It loads only once a code has been read
let script, box, token = "", waiting = [];
const give = t => { token = t; if (t) for (const f of waiting.splice(0)) f(t); };
function watch() {
  if (box !== undefined) return;
  if (!script) {
    script = document.createElement("script"); script.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit"; script.onload = watch;
    script.onerror = () => { script.remove(); script = null; say("send-msg", "The check that you're a person didn't load. An ad blocker may be stopping challenges.cloudflare.com.", true); }; document.head.append(script); return;
  }
  if (window.turnstile) box = window.turnstile.render("#check", { sitekey: "0x4AAAAAAHHDGn39iEL-jsBg", action: "character", theme: "dark", appearance: "interaction-only", callback: give, "expired-callback": () => give(""), "error-callback": () => { give(""); say("send-msg", "The check that you're a person had a problem. Reload the page, or try another browser.", true); return true; } });
}
const person = () => token ? Promise.resolve(token) : new Promise((ok, no) => { watch(); waiting.push(ok); setTimeout(() => no(new Error("The check that you're a person isn't done. If a box is shown above, tick it, then try again.")), 20000); });

async function count() {
  try { const s = await call("/v1/stats"), n = g => s.counts.filter(x => x.game === g).reduce((a, x) => a + x.n, 0); $("total").textContent = s.total ? `${many(s.total, "character")} so far: ${n("poe1").toLocaleString("en-US")} from Path of Exile and ${n("poe2").toLocaleString("en-US")} from Path of Exile 2.` : "No characters yet. Yours could be the first."; } catch { }
}

$("read").addEventListener("submit", async e => {
  e.preventDefault(); $("step2").hidden = $("done").hidden = true; say("read-msg", "Reading the code…");
  try {
    await start; const xml = await decode($("code").value), game = gameOf(xml); T = words[game] ??= terms(await json(`data/characters/terms-${game}.json`));
    const r = read(xml, T); raw = r.record; if (r.privateLeague) throw new Error("This character is in a private league. We only collect characters from public leagues.");
    if (!(raw.level >= MIN_LEVEL)) throw new Error(`Only characters at level ${MIN_LEVEL} or above can be added. This one is level ${raw.level || "unknown"}.`);
    const L = $("league"), known = LEAGUES[game].includes(raw.league); L.replaceChildren(new Option("Choose a league", ""), ...LEAGUES[game].map(n => new Option(n, n))); L.value = known ? raw.league : "";
    for (const k of ["hardcore", "ssf", "ruthless"]) $(k).checked = !!raw[k]; $("ruthless-row").hidden = game === "poe2"; $("agree").checked = false; $("game").textContent = FULL[game];
    const x = check({ ...raw, league: LEAGUES[game][0] }, T, LEAGUES); if (x.errors.length) throw new Error(x.errors[0]);
    raw.lines_removed = x.record.lines_removed; const c = x.record, f = r.found;
    $("who").textContent = `Level ${c.level} ${c.ascendancy || c.class}`;
    $("what").textContent = [c.main_skill && `Main skill: ${c.main_skill}`, many(c.items.length, "item"), many(c.skills.length, "skill group"), many(c.nodes.length, "passive skill")].filter(Boolean).join(" · ");
    const out = [f.account && "the marker of your account", f.character && "the marker of your character's name", f.link && "the link this build came from", f.notes && "your notes", f.rareNames && many(f.rareNames, "name of a rare item", "names of rare items"), f.itemNumbers && many(f.itemNumbers, "item number"), f.otherSets && many(f.otherSets, "other tree, gear, skill or settings set", "other tree, gear, skill and settings sets"), c.lines_removed && many(c.lines_removed, "item line we don't know", "item lines we don't know")].filter(Boolean);
    $("out").replaceChildren(...(out.length ? out : ["Nothing personal was in this code"]).map(t => el("li", t)));
    $("lost").hidden = !x.unknown.length; $("lines").replaceChildren(...x.unknown.map(t => el("li", t))); $("unsure").hidden = c.items_from_game * 2 >= c.items.length; $("step2").hidden = false; if (API) watch(); say("read-msg", "Done. Nothing has been sent yet."); refresh(); $("who").focus();
  } catch (x) { say("read-msg", x.message, true); }
});

function refresh() {          // builds the record again from what is chosen on the page, and shows exactly that
  const r = check({ ...raw, league: $("league").value, hardcore: $("hardcore").checked, ssf: $("ssf").checked, ruthless: !$("ruthless-row").hidden && $("ruthless").checked }, T, LEAGUES);
  clean = r.errors.length ? null : r.record; $("json").textContent = JSON.stringify(r.record, null, 1); return r;
}
for (const id of ["league", "hardcore", "ssf", "ruthless"]) $(id).addEventListener("change", refresh);

$("send").addEventListener("submit", async e => {
  e.preventDefault(); const r = refresh(); if (!clean) return say("send-msg", r.errors[0], true); if (!$("agree").checked) return say("send-msg", "Please tick the box first.", true); if (!API) return say("send-msg", "Adding characters isn't open yet. Nothing was sent.", true);
  const b = $("add"); b.disabled = true; say("send-msg", "Sending…");
  try {
    const a = await call("/v1/characters", { consent: true, person: await person(), character: clean, ...($("old").value.trim() ? { replace: $("old").value } : {}) });
    $("key").textContent = a.delete_code; $("mine").href = `${API}/v1/characters/${a.id}`; $("step2").hidden = true; $("done").hidden = false; $("code").value = $("old").value = ""; say("read-msg", ""); say("send-msg", ""); $("thanks").focus();
  } catch (x) { say("send-msg", x.message, true); } finally { b.disabled = false; give(""); if (box !== undefined) window.turnstile.reset(box); }          // each check counts for one try
});
$("copy").addEventListener("click", async () => { try { await navigator.clipboard.writeText($("key").textContent); $("copy").textContent = "Copied"; } catch { getSelection().selectAllChildren($("key")); $("copy").textContent = "Selected. Now copy it"; } });
$("remove").addEventListener("submit", async e => { e.preventDefault(); if (!API) return say("remove-msg", "Adding characters isn't open yet, so there is nothing to delete.", true); say("remove-msg", "Deleting…"); try { await call("/v1/delete", { code: $("gone").value }); $("gone").value = ""; say("remove-msg", "Deleted. It will be missing from the next daily download too."); } catch (x) { say("remove-msg", x.message, true); } });
