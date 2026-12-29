// Reads a Path of Building code and keeps only the game details of the character. Used by characters.html in the browser and by the server in api/.
//   decode(code)   turns the code into its XML text
//   read(xml, T)   picks out the parts we want
//   check(rec, T)  builds a new record from fields and words on our lists. Whatever is not on a list never gets in. The server runs this again.
// T comes from terms(json), where json is data/characters/terms-poe1.json or terms-poe2.json (made by scripts/character_terms.py).
export const VERSION = 1, MIN_LEVEL = 90, MAX_BYTES = 80000;

// A modifier with its numbers taken out, as in scripts/character_terms.py
export const shape = s => s.replace(/\{[^{}]*\}/g, "").replace(/[+-]?\(-?[\d.]+-+[\d.]+\)/g, "#").replace(/[+-]?(?:\d[\d,]*(?:\.\d+)?|#)/g, "#").replace(/\s+/g, " ").trim();
// Is this line on the list? The same line may say reduced where the list says increased, or carry the Bonded label of a rune
const SWAP = { increased: "reduced", reduced: "increased", more: "less", less: "more" };
function known(s, T) {
  s = shape(s).toLowerCase().replace(/^bonded: /, ""); if (T.mods.has(s) || T.mods.has("bonded: " + s)) return true;
  const w = s.replace(/\b(increased|reduced|more|less)\b/, x => SWAP[x]); return w !== s && (T.mods.has(w) || T.mods.has("bonded: " + w));
}
export function terms(j) {
  const T = { ...j }; for (const k of ["bases", "uniques", "gems", "extra", "settings", "choices", "stats", "mods"]) T[k] = new Set(k === "mods" ? j[k].map(s => s.toLowerCase()) : j[k]);
  T.spectreNames = new Set(Object.values(j.spectres)); return T;
}

export async function decode(code) {
  code = String(code).replace(/\s+/g, "");
  if (/^https?:|pobb\.in|pastebin|poe\.ninja/i.test(code)) throw new Error("That is a link. Open it, press Copy, and paste the long code here instead.");
  if (code.length < 200 || code.length > 600000 || !/^[\w+/=-]+$/.test(code)) throw new Error("That doesn't look like a Path of Building code. In Path of Building, open Import/Export Build and press Generate, then Copy.");
  let out = "", size = 0;
  try {
    const raw = Uint8Array.from(atob(code.replace(/-/g, "+").replace(/_/g, "/").replace(/=+$/, "")), c => c.charCodeAt(0)), d = new TextDecoder();
    const r = new Blob([raw]).stream().pipeThrough(new DecompressionStream("deflate")).getReader();
    for (let x; !(x = await r.read()).done;) { size += x.value.length; if (size > 8e6) throw 0; out += d.decode(x.value, { stream: true }); }
  } catch { throw new Error("The code could not be read. Copy the whole code again, from the first character to the last."); }
  if (!/<PathOfBuilding2?[\s>]/.test(out.slice(0, 400))) throw new Error("The code opened, but it isn't a Path of Building character.");
  return out;
}
export const gameOf = xml => /<PathOfBuilding2[\s>]/.test(xml.slice(0, 400)) ? "poe2" : "poe1";

// The league as Path of Building remembers it: "HC SSF Covens of Umbra" becomes its league and its mode
export function league(s) {
  s = String(s || ""); const m = { private: /\(PL\d+\)/i.test(s), hardcore: /\b(hardcore|hc)\b/i.test(s), ssf: /\b(ssf|solo self-found)\b/i.test(s), ruthless: /\bruthless\b|(^| )R /.test(s) };
  m.name = s.replace(/\b(hardcore|hc|ssf|solo self-found|ruthless)\b/gi, "").replace(/(^| )R /, " ").replace(/\s+/g, " ").trim() || (s ? "Standard" : ""); return m;
}

const KIND = ["enchant", "rune", "implicit", "fractured", "crafted", "desecrated", "mutated", "synthesis", "exarch", "eater", "scourge", "crucible", "vestigial"];
const FLAG = { Corrupted: "corrupted", "Twice Corrupted": "twice corrupted", Mirrored: "mirrored", Split: "split", "Fractured Item": "fractured", Sanctified: "sanctified", "Synthesised Item": "synthesised" };
const INFLUENCE = /^(Shaper|Elder|Crusader|Hunter|Redeemer|Warlord|Searing Exarch|Eater of Worlds) Item$/;
const NUMBER = { "Item Level": "item_level", Quality: "quality", LevelReq: "level_required", Armour: "armour", Evasion: "evasion", "Energy Shield": "energy_shield", Ward: "ward", "Runic Ward": "ward", Spirit: "spirit", "Charm Slots": "charm_slots", CatalystQuality: "catalyst_quality", "Talisman Tier": "talisman_tier", "Memory Strands": "memory_strands" };
const CATALYST = /^(Abrasive|Accelerating|Dextral|Fertile|Imbued|Intrinsic|Noxious|Prismatic|Sinistral|Tempering|Turbulent|Unstable|Flesh|Neural|Carapace|Uul-Netol's|Xoph's|Tul's|Esh's|Chayula's|Reaver|Sibilant|Skittering|Adaptive|Necrotic)$/;
const SLOT = /^(Weapon [12]|Helmet|Body Armour|Gloves|Boots|Amulet|Ring [123]|Belt|Graft [12]|Flask [1-5]|Charm [1-6]|Arm [12]|Leg [12]|Prospero's Coin [12])( ?Swap)?( (Abyssal|Jewel) Socket [1-6])?$/;
const TREE_JEWEL = "Passive tree";

// A rolled value for a line Path of Building stores as a range, such as "{range:0.5}+(10-20) to Strength"
const roll = (s, r) => s.replace(/\((-?[\d.]+)-(-?[\d.]+)\)/g, (_, a, b) => { const d = Math.max(...[a, b].map(x => (x.split(".")[1] || "").length)); return (+a + (+b - +a) * r).toFixed(d); });

function readItem(raw, T) {
  const L = raw.split("\n").map(x => x.trim()).filter(Boolean), it = { mods: [], influences: [], flags: [], runes: [] }; let i = 0, left = -1, pick = null;
  const r = /^Rarity: (\w+)/i.exec(L[i] || ""); it.rarity = r ? r[1].toLowerCase() : "normal"; if (r) i++; if (it.rarity === "relic") it.rarity = "unique";
  if (it.rarity === "unique" || it.rarity === "rare") {
    if (it.rarity === "unique") it.name = L[i]; it.base = L[i + 1];                                 // the made-up name of a rare item is not read
    if (!T.bases.has(it.base)) { const b = [L[i + 1], L[i]].map(x => baseIn(x, T)).find(Boolean); it.base = b || it.base; } i += 2;
  } else { it.base = baseIn(L[i], T); i++; }
  for (; i < L.length; i++) {
    let s = L[i], m;
    if (s in FLAG) { it.flags.push(FLAG[s]); continue; }
    if (/^Foil Unique/.test(s)) { it.flags.push("foil"); continue; }
    if (left < 0) {                                                                                   // the lines above the modifiers
      if (m = /^Implicits: (\d+)/.exec(s)) left = +m[1];
      else if (m = INFLUENCE.exec(s)) it.influences.push(m[1]);
      else if (/^Unique ID: \w/.test(s)) it.imported = true;                                          // the game's own number for the item: we note that there was one, not which
      else if (m = /^Selected Variant: (\d+)/.exec(s)) pick = new Set([m[1]]);
      else if (m = /^Selected Alt Variant(?: \w+)?: (\d+)/.exec(s)) (pick ??= new Set()).add(m[1]);
      else if (m = /^Rune: (.+)/.exec(s)) { if (m[1] !== "None") it.runes.push(m[1]); }
      else if (m = /^Sockets: ([A-Z -]+)$/.exec(s)) it.sockets = it.sockets ? it.sockets + " " + m[1].trim() : m[1].trim();
      else if (m = /^Catalyst: (.+)/.exec(s)) it.catalyst = m[1];
      else if ((m = /^([A-Za-z ]+): \+?(-?[\d.]+)/.exec(s)) && NUMBER[m[1]]) it[NUMBER[m[1]]] = +m[2];
      continue;
    }
    const tag = [...s.matchAll(/\{([a-zA-Z]+)(?::([^{}]*))?\}/g)], has = Object.fromEntries(tag.map(x => [x[1], x[2] ?? true])); s = s.replace(/\{[^{}]*\}/g, "").trim();
    const implicit = left > 0; if (left > 0) left--;
    if (has.variant && pick && !has.variant.split(",").some(v => pick.has(v))) continue;
    if (/\(-?[\d.]+-+[\d.]+\)/.test(s)) s = roll(s, has.range ? +has.range : .5);
    if (implicit && has.crafted) { delete has.crafted; has.enchant = true; }                          // Path of Building marks enchantments of Path of Exile 1 this way
    it.mods.push({ text: s, kind: KIND.filter(k => has[k] && !(k === "enchant" && has.rune) || k === "implicit" && implicit && !has.enchant && !has.rune && !has.scourge) });
  }
  return it;
}
function baseIn(s, T) { if (!s) return; if (T.bases.has(s)) return s; let best; for (const b of T.bases) if (b.length > (best?.length || 2) && s.includes(b)) best = b; return best; }

export function read(xml, T, Parser = globalThis.DOMParser) {
  const doc = new Parser().parseFromString(xml, "text/xml"), root = doc.documentElement, kids = (e, n) => e ? [...e.childNodes].filter(x => x.nodeName === n) : [], at = (e, n) => e?.getAttribute(n) || "";
  if (!root || !/^PathOfBuilding2?$/.test(root.nodeName)) throw new Error("The code opened, but it isn't a Path of Building character.");
  const game = root.nodeName === "PathOfBuilding2" ? "poe2" : "poe1", B = kids(root, "Build")[0], R = { game }, active = (box, one, id) => { const L = kids(box, one); return L.find(x => at(x, "id") === id) || L[0]; };
  R.level = +at(B, "level"); R.class = at(B, "className"); R.ascendancy = at(B, "ascendClassName");
  const imp = kids(root, "Import")[0]; R.realm = at(imp, "lastRealm"); const hint = league(at(imp, "lastLeague"));

  const tree = kids(root, "Tree")[0], spec = kids(tree, "Spec")[(+at(tree, "activeSpec") || 1) - 1] || kids(tree, "Spec")[0], ints = s => (s.match(/\d+/g) || []).map(Number);
  R.tree = at(spec, "treeVersion"); R.nodes = ints(at(spec, "nodes")); R.masteries = [...at(spec, "masteryEffects").matchAll(/\{(\d+),(\d+)\}/g)].map(m => [+m[1], +m[2]]); R.second_ascendancy = T.second[+at(spec, "secondaryAscendClassId") - 1] || "";
  for (const n of [1, 2]) R["weapon_set_" + n + "_nodes"] = ints(at(kids(spec, "WeaponSet" + n)[0], "nodes"));
  const over = kids(spec, "Overrides")[0], attr = kids(over, "AttributeOverride")[0];
  R.tattoos = kids(over, "Override").map(o => [+at(o, "nodeId"), at(o, "dn")]);
  R.attribute_nodes = { strength: ints(at(attr, "strNodes")), dexterity: ints(at(attr, "dexNodes")), intelligence: ints(at(attr, "intNodes")) };

  const items = kids(root, "Items")[0], by = new Map(kids(items, "Item").map(x => [at(x, "id"), x])), set = active(items, "ItemSet", at(items, "activeItemSet")) || items, taken = new Set(R.nodes);
  const put = (id, slot, node) => { const x = by.get(id); if (!x) return; const text = [...x.childNodes].filter(n => n.nodeType === 3 || n.nodeType === 4).map(n => n.nodeValue).join(""); R.items.push({ slot, ...(node ? { node } : {}), ...readItem(text, T) }); };
  R.items = []; for (const s of kids(set, "Slot")) if (at(s, "itemId") !== "0" && !/^Jewel \d/.test(at(s, "name"))) put(at(s, "itemId"), at(s, "name"));
  for (const s of kids(kids(spec, "Sockets")[0], "Socket")) if (at(s, "itemId") !== "0" && taken.has(+at(s, "nodeId"))) put(at(s, "itemId"), TREE_JEWEL, +at(s, "nodeId"));
  R.body_runes = kids(set, "RuneSlot").map(x => at(x, "runeName")).filter(x => x && x !== "None");

  const skills = kids(root, "Skills")[0], group = kids(active(skills, "SkillSet", at(skills, "activeSkillSet")) || skills, "Skill"), main = +at(B, "mainSocketGroup") || 1;
  R.skills = group.map((g, i) => {
    const gems = kids(g, "Gem").map(x => ({ name: at(x, "nameSpec"), level: +at(x, "level"), quality: +at(x, "quality"), count: +at(x, "count") || 1, support: /^Support|Gems?\/Support/.test(at(x, "skillId")) || /SupportGem/.test(at(x, "gemId")), enabled: at(x, "enabled") !== "false" }));
    const use = gems.filter(x => !x.support && x.enabled); if (i === main - 1 && use.length) R.main_skill = (use[(+at(g, "mainActiveSkill") || 1) - 1] || use[0]).name;
    return { slot: at(g, "slot"), enabled: at(g, "enabled") !== "false" && at(g, "removed") !== "true", main: i === main - 1, gems };
  }).filter(g => g.gems.length);
  R.spectres = kids(B, "Spectre").map(x => T.spectres[at(x, "id")]).filter(Boolean);

  R.stats = {}; for (const s of kids(B, "PlayerStat")) R.stats[at(s, "stat")] = +at(s, "value");
  const conf = kids(root, "Config")[0], cs = active(conf, "ConfigSet", at(conf, "activeConfigSet")) || conf; R.settings = {};
  for (const s of kids(cs, "Input")) { const n = at(s, "name"); R.settings[n] = s.hasAttribute("number") ? +at(s, "number") : s.hasAttribute("boolean") ? at(s, "boolean") === "true" : at(s, "string"); }
  R.league = hint.name; R.hardcore = hint.hardcore; R.ssf = hint.ssf; R.ruthless = hint.ruthless || /ruthless/.test(R.tree);
  // What the code holds about the player, so the page can say what was taken out. Only yes or no and counts, never the text
  const raw = [...by.values()].map(x => x.textContent), text = e => (e?.textContent || "").trim();
  const found = { account: !!at(imp, "lastAccountHash"), character: !!at(imp, "lastCharacterHash"), link: !!at(imp, "importLink"), notes: !!text(kids(root, "Notes")[0]), itemNumbers: raw.filter(x => /^\s*Unique ID: \w/m.test(x)).length, rareNames: raw.filter(x => /^\s*Rarity: RARE/im.test(x)).length, otherSets: ["Spec", "ItemSet", "SkillSet", "ConfigSet"].reduce((n, k, i) => n + Math.max(0, kids([tree, items, skills, conf][i], k).length - 1), 0) };
  return { record: R, privateLeague: hint.private, found };
}

// Returns { record, removed, unknown, errors }. unknown holds the item lines left out, for the page to show. They are never sent. The record is new: only fields named here, holding only numbers, yes or no, and words on our lists.
export function check(R, T, LEAGUES) {
  const errors = [], removed = {}, unknown = [], drop = k => { removed[k] = (removed[k] || 0) + 1; }, arr = (x, n) => Array.isArray(x) ? x.slice(0, n) : [], obj = x => x && typeof x === "object" && !Array.isArray(x) ? x : {};
  const num = (x, a, b, dec = 4) => typeof x === "number" && isFinite(x) && x >= a && x <= b ? +x.toFixed(dec) : undefined, ids = (x, n) => [...new Set(arr(x, n).filter(v => Number.isInteger(v) && v > 0 && v < 1e6))].sort((a, b) => a - b);
  const word = (x, set, k) => { if (x === undefined || x === null || x === "") return undefined; if (typeof x === "string" && set.has(x)) return x; drop(k); return undefined; };
  R = obj(R); const O = { v: VERSION, game: R.game === "poe2" ? "poe2" : "poe1" }, need = (ok, msg) => { if (!ok) errors.push(msg); return ok; };

  O.league = (LEAGUES[O.game] || []).includes(R.league) ? R.league : undefined; need(O.league, "Choose the league this character is in.");
  O.hardcore = R.hardcore === true; O.ssf = R.ssf === true; O.ruthless = R.ruthless === true; if (/^(PC|XBOX|SONY)$/.test(R.realm)) O.platform = R.realm === "SONY" ? "PlayStation" : R.realm === "XBOX" ? "Xbox" : "PC";
  O.level = Number.isInteger(R.level) && R.level >= 1 && R.level <= 100 ? R.level : 0; need(O.level >= MIN_LEVEL, `Only characters at level ${MIN_LEVEL} or above can be added. This one is level ${O.level || "unknown"}.`);
  O.class = Object.hasOwn(T.classes, R.class) ? R.class : undefined; if (need(O.class, "We don't know this character's class.")) O.ascendancy = word(R.ascendancy === "None" ? "" : R.ascendancy, new Set(T.classes[O.class]), "ascendancy");
  O.second_ascendancy = word(R.second_ascendancy, new Set(T.second), "ascendancy"); O.main_skill = word(R.main_skill, T.gems, "gems");

  if (/^\d_\d{1,2}(_ruthless)?(_alternate)?$/.test(R.tree)) O.tree = R.tree;
  O.nodes = ids(R.nodes, 400); need(O.nodes.length >= 60, "The passive tree is empty or incomplete. Import the character in Path of Building first.");
  const named = k => O.nodes.map(n => T.nodes[n]).filter(x => x && x[1] === k).map(x => x[0]).sort(); O.keystones = named("k"); O.notables = named("n");
  O.masteries = arr(R.masteries, 60).filter(x => Array.isArray(x) && ids(x, 2).length && x.length === 2).map(x => [ids([x[0]], 1)[0], ids([x[1]], 1)[0]]).filter(x => x[0] && x[1]);
  for (const k of ["weapon_set_1_nodes", "weapon_set_2_nodes"]) O[k] = ids(R[k], 100);
  O.tattoos = arr(R.tattoos, 80).map(x => { const n = ids([x?.[0]], 1)[0], t = word(x?.[1], T.extra, "tattoos"); return n && t && [n, t]; }).filter(Boolean);
  O.attribute_nodes = {}; for (const k of ["strength", "dexterity", "intelligence"]) { const v = ids(obj(R.attribute_nodes)[k], 200); if (v.length) O.attribute_nodes[k] = v; }

  O.items = arr(R.items, 60).map(x => {
    x = obj(x); if (typeof x.slot !== "string" || !(SLOT.test(x.slot) || x.slot === TREE_JEWEL)) { drop("items"); return; }
    const y = { slot: x.slot, node: x.slot === TREE_JEWEL ? ids([x.node], 1)[0] : undefined, rarity: ["normal", "magic", "rare", "unique"].includes(x.rarity) ? x.rarity : "normal", base: word(x.base, T.bases, "base types") };
    if (y.rarity === "unique" && typeof x.name === "string") { const f = /^Foulborn /i.test(x.name), n = word(x.name.replace(/^Foulborn /i, ""), T.uniques, "unique item names"); if (n) y.name = (f ? "Foulborn " : "") + n; }
    for (const k of new Set(Object.values(NUMBER))) y[k] = num(x[k], -100, 20000, 0);
    if (typeof x.sockets === "string" && /^[RGBWASJ]([ -][RGBWASJ]){0,7}$/.test(x.sockets)) y.sockets = x.sockets;
    if (typeof x.catalyst === "string" && CATALYST.test(x.catalyst)) y.catalyst = x.catalyst;
    y.influences = arr(x.influences, 4).filter(v => typeof v === "string" && INFLUENCE.test(v + " Item")); y.flags = arr(x.flags, 8).filter(v => v === "foil" || Object.values(FLAG).includes(v)); y.runes = arr(x.runes, 8).map(v => word(v, T.extra, "runes")).filter(Boolean);
    y.imported = x.imported === true;
    y.mods = arr(x.mods, 50).map(m => {
      m = obj(m); const s = typeof m.text === "string" ? m.text.replace(/\s+/g, " ").trim() : "";
      if (!s || s.length > 300 || !known(s, T) || /\d{6}|\{|\}/.test(s)) { drop("item lines"); if (s) unknown.push(s); return; }
      return { text: s, kind: KIND.filter(k => arr(m.kind, 9).includes(k)) };
    }).filter(Boolean);
    return y;
  }).filter(Boolean);
  const worn = O.items.filter(x => x.slot !== TREE_JEWEL); need(worn.length >= 6, "This character wears fewer than 6 items. Import its items in Path of Building first.");
  O.items_from_game = O.items.filter(x => x.imported).length;
  O.lines_removed = (num(R.lines_removed, 0, 500, 0) || 0) + (removed["item lines"] || 0);
  O.body_runes = arr(R.body_runes, 30).map(v => word(v, T.extra, "runes")).filter(Boolean);

  O.skills = arr(R.skills, 60).map(g => { g = obj(g); return {
    slot: typeof g.slot === "string" && SLOT.test(g.slot) ? g.slot : undefined, enabled: g.enabled === true, main: g.main === true,
    gems: arr(g.gems, 12).map(x => { x = obj(x); const n = word(x.name, T.gems, "gems"); return n && { name: n, level: num(x.level, 0, 60, 0), quality: num(x.quality, 0, 100, 0), count: num(x.count, 2, 99, 0), support: x.support === true, enabled: x.enabled === true }; }).filter(Boolean) }; }).filter(g => g.gems.length);
  need(O.skills.length, "This character has no skill gems. Import its skills in Path of Building first.");
  O.spectres = arr(R.spectres, 60).map(v => word(v, T.spectreNames, "spectres")).filter(Boolean);
  O.stats = {}; for (const [k, v] of Object.entries(obj(R.stats)).slice(0, 400)) if (T.stats.has(k) && num(v, -1e15, 1e15, 2) !== undefined) O.stats[k] = num(v, -1e15, 1e15, 2); else drop("calculated stats");
  O.settings = {}; for (const [k, v] of Object.entries(obj(R.settings)).slice(0, 700)) if (T.settings.has(k) && (typeof v === "boolean" || num(v, -1e9, 1e9) !== undefined || typeof v === "string" && T.choices.has(v))) O.settings[k] = v; else if (!/^quest/.test(k)) drop("settings");

  const tidy = x => { if (Array.isArray(x)) return x.map(tidy); if (x && typeof x === "object") return Object.fromEntries(Object.entries(x).map(([k, v]) => [k, tidy(v)]).filter(([, v]) => v !== undefined && !(Array.isArray(v) && !v.length) && !(v && typeof v === "object" && !Array.isArray(v) && !Object.keys(v).length))); return x; };
  const record = tidy(O); need(JSON.stringify(record).length <= MAX_BYTES, "This character is larger than we can store."); return { record, removed, unknown, errors };
}
// The same text for the same character, to spot one that is already in the database
export const print = r => JSON.stringify([r.game, r.class, r.ascendancy, r.level, r.nodes, r.items.map(x => [x.slot, x.node, x.name, x.base, (x.mods || []).map(m => m.text).sort()]).sort((a, b) => JSON.stringify(a) < JSON.stringify(b) ? -1 : 1)]);
