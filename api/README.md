# Submitted characters: the API and its server

Players add their own characters, level 90 or above, on [the site](https://wraeclastbythenumbers.com/characters.html). The data is free to use under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
If you need all of it, use the daily files in the [characters branch](https://github.com/DBAggie/wraeclast-by-the-numbers/tree/characters).

## Reading

The address is `https://wraeclast-characters.dbaggie.workers.dev`. Every answer is JSON, and any site may call it.

| Request | Answer |
|---|---|
| `GET /v1/characters?game=poe2&ascendancy=Deadeye&limit=20` | Characters, at most 40 at a time. `game` is `poe1` or `poe2`. With a game you can also give one of `league`, `class` or `ascendancy` |
| `GET /v1/characters?...&after=ID` | The next page. Use the `next` value of the page before; it is `null` at the end |
| `GET /v1/characters/ID` | One character |
| `GET /v1/players?days=7` | Steam player counts of both games, every 15 minutes since December 29, 2026 (UTC), at most 31 days. A failed reading is left out |
| `GET /v1/steam?days=7` | Once a day since December 29, 2026: the share of Steam's players with each achievement, and the number of positive and negative reviews. At most 92 days |
| `GET /v1/stats` | How many there are by game, league, class and ascendancy. Counted at most once a minute, or once an hour above 500 characters |

The limit is 60 requests a minute for each address. The free plan also has a daily limit for everyone together, so please don't poll. Answers are kept for up to a minute.

## A record

Empty fields are left out.

| Field | Meaning |
|---|---|
| id, week | A random id, and the Monday of the week it was added (UTC). The exact time isn't stored |
| game, league, hardcore, ssf, ruthless, platform | Chosen by the player. `platform` only if Path of Building knew it |
| level, class, ascendancy, second_ascendancy, main_skill | `main_skill` is the one selected in Path of Building |
| tree, nodes, keystones, notables, masteries, tattoos | The passive tree: version, node numbers, and names from the newest tree. Masteries are pairs of node and effect |
| weapon_set_1_nodes, weapon_set_2_nodes, attribute_nodes, body_runes | Path of Exile 2 only |
| items | Slot, rarity, base, name (uniques only), levels, quality, sockets, influences, runes, flags, and every modifier with its roll. `kind` says if it is implicit, crafted, fractured and so on. Jewels in the tree have the slot `Passive tree` and a node number |
| items_from_game | How many items carried the game's own marker, so they were imported and not made up in Path of Building |
| lines_removed | Item lines we left out because their wording isn't on our list, for example from old items |
| skills | Groups of gems with level and quality. `main` marks the selected group |
| stats | What Path of Building calculated. It depends on `settings`, so damage is not comparable between characters without a look at those |
| settings | The assumptions chosen in Path of Building, such as charges or enemy state |

## What is never stored

Account and character names or their hashes, notes, links, names of rare items, the game's item numbers, titles, custom modifiers, IP addresses and the time.
`assets/character.js` builds each record from lists of game terms (`data/characters/terms-*.json`), first in the player's browser and again on the server. Text that isn't on a list can't get in.
A delete code is stored only as a SHA-256 hash. Cloudflare Turnstile checks that a person sends the form; we don't pass on or store anything from that check.

## Running the server

It is a Cloudflare Worker with a D1 database, and it fits the free plan: about 25,000 characters.

1. In the [Cloudflare dashboard](https://dash.cloudflare.com), choose Workers & Pages, Create, Import a repository, and pick this repository.
2. Set the root directory to `api`. Name the project `wraeclast-characters`, leave the build command empty and keep the deploy command `npx wrangler deploy`. The server creates its own tables. On another account, first take `database_id` out of `api/wrangler.jsonc`, and the first deploy creates the database.
3. Make a Turnstile widget for the site's address, put its sitekey in `assets/characters-page.js`, and store its secret in the server's settings as `TURNSTILE_SECRET`.
4. Put the server's address in `data/characters/api.json` and run `python scripts/publish.py`. That opens the form and adds the page to the menu.

Every push to `main` updates the server. To test on your own computer: `cd api`, `npm install`, `npx wrangler dev`.

To remove an entry by hand, open the database in the dashboard (Storage & Databases, D1) and run `DELETE FROM characters WHERE id = 'ID';` in its console.
New items or gems after an update: run `scripts/character_terms.py`. New leagues: run it after updating the site data, or add the name to `data/characters/leagues.json`.
