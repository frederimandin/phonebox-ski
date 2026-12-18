const test = require('node:test');
const assert = require('node:assert/strict');
const { buildView } = require('../ski/view.js');

const t = (key) => key;
const NOW = new Date('2026-12-18T12:00:00Z');

const WEEKEND = [
  { date: '2026-12-19', weatherCode: 75, tMinC: -2.3, tMaxC: 2.5, windMaxKmh: 20.3, snowCm: 13.95, precipMm: 22.9 },
  { date: '2026-12-20', weatherCode: 0, tMinC: -5, tMaxC: 1, windMaxKmh: 8, snowCm: 0, precipMm: 0 },
];

// Real values of 2026-12-18: Alpe d'Huez, partly open.
function alpe() {
  return {
    v: 2,
    station: { slug: 'alpe-d-huez', name: "Alpe d'Huez", baseM: 1860, summitM: 3330 },
    fetchedAt: '2026-12-18T12:00:00',
    declared: {
      status: 'partial', reportedAt: '2026-12-18T10:00:33.000Z', baseCm: 53, summitCm: 190,
      lastSnowfall: '2026-11-25', slopesOpen: 70, slopesTotal: 112, liftsOpen: 51, liftsTotal: 68,
      declarant: 'Office de Tourisme', sourceUrl: 'https://www.alpedhuez.com/',
    },
    modelled: { baseCm: 18, summitCm: 53, windKmh: 34.4 },
    flags: { stale: false, missing: false },
    weekend: JSON.parse(JSON.stringify(WEEKEND)),
  };
}

// Les 7 Laux, closed before the opening.
function laux() {
  const d = alpe();
  d.station = { slug: 'sept-laux', name: 'Les 7 Laux', baseM: 1350, summitM: 2400 };
  d.declared = {
    status: 'closed', reportedAt: '2026-12-18T10:08:47.000Z', baseCm: null, summitCm: null, lastSnowfall: null,
    slopesOpen: 0, slopesTotal: 51, liftsOpen: 0, liftsTotal: 22, declarant: 'OT des 7 Laux', sourceUrl: null,
  };
  d.modelled = { baseCm: 0, summitCm: 49, windKmh: 37.9 };
  return d;
}

test('empty when data is missing', () => {
  const v = buildView(undefined, t, NOW);
  assert.equal(v.empty, true);
  assert.equal(v.title, 'ui.noData');
});

test("Alpe d'Huez: reported figures, no badge, partial state", () => {
  const v = buildView(alpe(), t, NOW);
  assert.equal(v.title, "Alpe d'Huez");
  assert.deepEqual(v.snow.map((s) => [s.label, s.measured, s.modelled, s.check, s.modelOnly]), [
    ['ui.base', '53 cm', '18 cm', false, false],
    ['ui.summit', '190 cm', '53 cm', false, false],
  ]);
  assert.deepEqual(v.state, { key: 'partial', label: 'ui.status.partial' });
  assert.equal(v.slopes, '70/112');
  assert.equal(v.lifts, '51/68');
  assert.equal(v.lastSnow, '25/11');
  assert.equal(v.wind, '34 km/h');
});

test('Les 7 Laux closed with a fresh report: closed state, measures "–", no badge', () => {
  const v = buildView(laux(), t, NOW);
  assert.deepEqual(v.state, { key: 'closed', label: 'ui.status.closed' });
  assert.deepEqual(v.snow.map((s) => [s.measured, s.check, s.modelOnly]), [['–', false, false], ['–', false, false]]);
  assert.equal(v.slopes, '0/51');
  assert.equal(v.lifts, '0/22');
  assert.equal(v.lastSnow, null);
});

test('closed with an old report: badge on both rows', () => {
  const d = laux();
  d.flags.stale = true;
  assert.deepEqual(buildView(d, t, NOW).snow.map((s) => s.check), [true, true]);
});

test('missing measure while not closed: badge and model alone', () => {
  const d = alpe();
  d.declared.status = 'open';
  d.declared.baseCm = null;
  d.declared.summitCm = null;
  d.flags.missing = true;
  const v = buildView(d, t, NOW);
  assert.deepEqual(v.snow.map((s) => [s.measured, s.modelled, s.check, s.modelOnly]), [
    ['', '18 cm', true, true],
    ['', '53 cm', true, true],
  ]);
});

test('a single missing measure while not closed: that row shows the model alone, no badge', () => {
  const d = alpe();
  d.declared.baseCm = null;
  const v = buildView(d, t, NOW);
  assert.equal(v.snow[0].modelOnly, true);
  assert.equal(v.snow[0].check, false);
  assert.equal(v.snow[1].modelOnly, false);
});

test('unknown status: unknown state', () => {
  const d = alpe();
  d.declared.status = 'unknown';
  assert.deepEqual(buildView(d, t, NOW).state, { key: 'unknown', label: 'ui.status.unknown' });
  d.declared.status = 'n-importe-quoi';
  assert.equal(buildView(d, t, NOW).state.key, 'unknown');
});

test('old v1 format or another version: empty view, no exception', () => {
  assert.equal(buildView({ v: 1, station: { name: 'X' }, measured: {} }, t, NOW).empty, true);
  assert.equal(buildView({ v: 3, station: { name: 'X' } }, t, NOW).empty, true);
  assert.equal(buildView({ v: 2 }, t, NOW).empty, true);
  assert.equal(buildView('texte', t, NOW).empty, true);
});

test('missing values: "–" and never NaN or undefined', () => {
  const d = alpe();
  d.declared = { status: 'unknown', reportedAt: null };
  d.modelled = {};
  d.flags = {};
  d.weekend = [{}, {}];
  const v = buildView(d, t, NOW);
  const text = JSON.stringify(v);
  assert.ok(!/NaN|undefined/.test(text), text);
  assert.equal(v.slopes, '–');
  assert.equal(v.lifts, '–');
  assert.equal(v.wind, null);
  assert.equal(v.lastSnow, null);
  assert.equal(v.updated, '');
  assert.equal(v.days[0].temps, '–');
  assert.equal(v.snow[0].measured, '–');
  assert.equal(v.snow[0].modelOnly, false);
});

test('no blocks at all: no exception', () => {
  const v = buildView({ v: 2, station: { name: 'X' }, weekend: 'oups' }, t, NOW);
  assert.equal(v.empty, false);
  assert.equal(v.state.key, 'unknown');
  assert.deepEqual(v.days, []);
  assert.ok(!/NaN|undefined/.test(JSON.stringify(v)));
});

test('modelled wind rounded, or null', () => {
  const d = alpe();
  d.modelled.windKmh = 17.4;
  assert.equal(buildView(d, t, NOW).wind, '17 km/h');
  d.modelled.windKmh = null;
  assert.equal(buildView(d, t, NOW).wind, null);
});

test('last snowfall: dd/mm, or null when missing or unreadable', () => {
  const d = alpe();
  d.declared.lastSnowfall = '2026-03-07';
  assert.equal(buildView(d, t, NOW).lastSnow, '07/03');
  d.declared.lastSnowfall = 'hier';
  assert.equal(buildView(d, t, NOW).lastSnow, null);
});

test('weather icon by code', () => {
  const icon = (code) => {
    const d = alpe();
    d.weekend[0].weatherCode = code;
    return buildView(d, t, NOW).days[0].icon;
  };
  assert.equal(icon(75), 'snow');
  assert.equal(icon(86), 'snow');
  assert.equal(icon(0), 'sun');
  assert.equal(icon(2), 'partly');
  assert.equal(icon(3), 'cloud');
  assert.equal(icon(45), 'fog');
  assert.equal(icon(61), 'rain');
  assert.equal(icon(80), 'rain');
  assert.equal(icon(95), 'thunder');
  assert.equal(icon(null), 'unknown');
  assert.equal(icon(1234), 'unknown');
});

test('days: labels, temperatures, snow and wind rounded', () => {
  const v = buildView(alpe(), t, NOW);
  assert.deepEqual(v.days.map((d) => d.label), ['ui.sat', 'ui.sun']);
  assert.equal(v.days[0].temps, '-2° / 3°');
  assert.equal(v.days[0].snow, '14 cm');
  assert.equal(v.days[0].wind, '20 km/h');
  assert.equal(v.days[1].snow, '0 cm');
});

test('update time formatted from declared.reportedAt', () => {
  const v = buildView(alpe(), t, NOW);
  assert.match(v.updated, /^ui\.updated 18\/12 \d\d:\d\d$/);
});

test('unreadable update time: empty string', () => {
  const d = alpe();
  d.declared.reportedAt = 'not a date';
  assert.equal(buildView(d, t, NOW).updated, '');
});
