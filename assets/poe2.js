/* What the Path of Exile 2 pages share: league names, currency names, and the class every page builds on. */
const V = ['0.1', '0.2', '0.3', '0.4', '0.5', '0.5.5', '1.0'], OLD = V.slice(0, 6);
const NM = { '0.1': 'Early Access launch', '0.2': 'Dawn of the Hunt', '0.3': 'Rise of the Abyssal', '0.4': 'Fate of the Vaal', '0.5': 'Runes of Aldur', '0.5.5': 'Forbidden Rites', '1.0': 'Conquerors of Wraeclast' };
const CN = { ex: 'Exalted Orb', ch: 'Chaos Orb', ann: 'Orb of Annulment', whi: 'Omen of Whittling', fra: 'Fracturing Orb', pex: 'Perfect Exalted Orb', pch: 'Perfect Chaos Orb', lig: 'Omen of Light', hin: "Hinekora's Lock", mir: 'Mirror of Kalandra' };
const SHORT = { ex: 'Exalted', ch: 'Chaos', ann: 'Annulment', whi: 'Whittling', fra: 'Fracturing', pex: 'Perfect Exalted', pch: 'Perfect Chaos', lig: 'Light', hin: "Hinekora's Lock", mir: 'Mirror', vol: 'Trade value' };
const UNIT = { ex: 'Exalted Orbs per Divine', ch: 'Chaos Orbs per Divine', ann: 'Orb of Annulment, in Divines', whi: 'Omen of Whittling, in Divines', fra: 'Fracturing Orb, in Divines', pex: 'Perfect Exalted Orb, in Divines', pch: 'Perfect Chaos Orb, in Divines', lig: 'Omen of Light, in Divines', hin: "Hinekora's Lock, in Divines", mir: 'Mirror of Kalandra, in Divines', vol: 'Total trade value per day, in Divines' };
class Base extends Tools {
  num(v) { return v >= 1e6 ? (v / 1e6).toFixed(1) + 'M' : v >= 10 ? Math.round(v).toLocaleString('en-US') : v >= 1 ? v.toFixed(1) : v.toFixed(v < 0.1 ? 3 : 2); }
  k(v) { return !v ? '0' : v >= 1e6 ? (v / 1e6).toFixed(1) + 'M' : v >= 1e4 ? Math.round(v / 1e3) + 'K' : this.num(v); }
  name(v) { return v + ' ' + NM[v]; }
  modes(m) { return [['s', 'Softcore'], ['h', 'Hardcore']].map(([k, n]) => this.btn(m === k, n, { m: k })); }
}
