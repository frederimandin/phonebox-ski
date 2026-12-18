/* View model: a pure function with no DOM access. It reads the `v: 2` record pushed by the collector. */
(function (root) {
  var DASH = '–';

  function num(value) {
    return typeof value === 'number' && isFinite(value) ? value : null;
  }
  function cm(value) {
    var n = num(value);
    return n === null ? DASH : Math.round(n) + ' cm';
  }
  function ratio(open, total) {
    var o = num(open), tot = num(total);
    return o === null || tot === null ? DASH : o + '/' + tot;
  }
  function pad(n) {
    return (n < 10 ? '0' : '') + n;
  }

  function icon(code) {
    var c = num(code);
    if (c === null) return 'unknown';
    if (c === 0 || c === 1) return 'sun';
    if (c === 2) return 'partly';
    if (c === 3) return 'cloud';
    if (c === 45 || c === 48) return 'fog';
    if ((c >= 51 && c <= 57) || (c >= 61 && c <= 67) || (c >= 80 && c <= 82)) return 'rain';
    if ((c >= 71 && c <= 77) || c === 85 || c === 86) return 'snow';
    if (c >= 95 && c <= 99) return 'thunder';
    return 'unknown';
  }

  function day(entry, label) {
    var lo = num(entry.tMinC), hi = num(entry.tMaxC);
    var snow = num(entry.snowCm), wind = num(entry.windMaxKmh);
    return {
      label: label,
      icon: icon(entry.weatherCode),
      temps: lo === null || hi === null ? DASH : Math.round(lo) + '° / ' + Math.round(hi) + '°',
      snow: snow === null ? DASH : Math.round(snow) + ' cm',
      wind: wind === null ? DASH : Math.round(wind) + ' km/h',
    };
  }

  var STATES = { open: 1, partial: 1, closed: 1, unknown: 1 };

  function snowRow(label, measured, modelled, flags, closed) {
    var missing = num(measured) === null && !closed;
    var modelOnly = missing && num(modelled) !== null;
    return {
      label: label,
      measured: modelOnly ? '' : cm(measured),
      modelled: cm(modelled),
      check: !!(flags.stale || flags.missing),
      modelOnly: modelOnly,
    };
  }

  function updated(iso, t) {
    if (typeof iso !== 'string') return '';
    var d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    return t('ui.updated') + ' ' + pad(d.getDate()) + '/' + pad(d.getMonth() + 1) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
  }

  function shortDay(iso) {
    var m = typeof iso === 'string' && /^(\d{4})-(\d\d)-(\d\d)$/.exec(iso);
    return m ? m[3] + '/' + m[2] : null;
  }

  function emptyView(t) {
    return { empty: true, title: t('ui.noData'), updated: '', state: null, snow: [], slopes: DASH, lifts: DASH, lastSnow: null, wind: null, days: [] };
  }

  function buildView(data, t, now) {
    if (!data || typeof data !== 'object' || data.v !== 2 || !data.station || typeof data.station.name !== 'string') {
      return emptyView(t);
    }
    var dec = data.declared || {}, mod = data.modelled || {}, flags = data.flags || {};
    var key = STATES[dec.status] === 1 ? dec.status : 'unknown';
    var wind = num(mod.windKmh);
    var weekend = Array.isArray(data.weekend) ? data.weekend : [];
    return {
      empty: false,
      title: data.station.name,
      updated: updated(dec.reportedAt, t),
      state: { key: key, label: t('ui.status.' + key) },
      snow: [
        snowRow(t('ui.base'), dec.baseCm, mod.baseCm, flags, key === 'closed'),
        snowRow(t('ui.summit'), dec.summitCm, mod.summitCm, flags, key === 'closed'),
      ],
      slopes: ratio(dec.slopesOpen, dec.slopesTotal),
      lifts: ratio(dec.liftsOpen, dec.liftsTotal),
      lastSnow: shortDay(dec.lastSnowfall),
      wind: wind === null ? null : Math.round(wind) + ' km/h',
      days: weekend.slice(0, 2).map(function (entry, i) {
        return day(entry || {}, t(i === 0 ? 'ui.sat' : 'ui.sun'));
      }),
    };
  }

  root.SkiView = { buildView: buildView };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.SkiView;
})(typeof globalThis !== 'undefined' ? globalThis : this);
