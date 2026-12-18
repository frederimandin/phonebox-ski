(function () {
  var ICONS = { sun: '☀️', partly: '⛅', cloud: '☁️', fog: '🌫️', rain: '🌧️', snow: '🌨️', thunder: '⛈️', unknown: '–' };

  function $(id) { return document.getElementById(id); }
  function set(el, text) { el.textContent = text == null ? '' : String(text); }

  function setRow(row, snow, t) {
    set(row.querySelector('.label'), snow.label);
    var measured = row.querySelector('.measured');
    var model = row.querySelector('.model');
    var badge = row.querySelector('.badge');
    row.classList.toggle('model-only', snow.modelOnly);
    if (snow.modelOnly) {
      set(measured, snow.modelled);
      set(model, t('ui.model'));
      model.removeAttribute('data-prefix');
    } else {
      set(measured, snow.measured);
      set(model, snow.modelled === '–' ? '' : snow.modelled);
      model.setAttribute('data-prefix', t('ui.model'));
    }
    badge.hidden = !snow.check;
    set(badge, snow.check ? t('ui.check') : '');
  }

  function setDay(el, day) {
    set(el.querySelector('.d-label'), day.label);
    set(el.querySelector('.d-icon'), ICONS[day.icon] || ICONS.unknown);
    set(el.querySelector('.d-temps'), day.temps);
    set(el.querySelector('.d-snow'), day.snow);
    set(el.querySelector('.d-wind'), day.wind);
  }

  function render(items) {
    var t = function (key) { return phonebox.t(key); };
    var entry = items && items['ski.' + phonebox.options.slug];
    var view = SkiView.buildView(entry && entry.data, t, new Date());
    var empty = view.empty;

    set($('title'), empty ? '' : view.title);
    set($('updated'), view.updated);
    var state = $('state');
    state.hidden = empty || !view.state;
    state.className = empty || !view.state ? '' : 'state-' + view.state.key;
    set(state, empty || !view.state ? '' : view.state.label);
    $('empty').hidden = !empty;
    set($('empty'), empty ? view.title : '');
    ['snow', 'stats', 'days'].forEach(function (id) { $(id).hidden = empty; });
    if (empty) return;

    setRow($('row0'), view.snow[0], t);
    setRow($('row1'), view.snow[1], t);
    set($('k-slopes'), t('ui.slopes'));
    set($('v-slopes'), view.slopes);
    set($('k-lifts'), t('ui.lifts'));
    set($('v-lifts'), view.lifts);
    set($('k-lastsnow'), t('ui.lastSnow'));
    set($('v-lastsnow'), view.lastSnow);
    $('stat-lastsnow').hidden = view.lastSnow === null;
    set($('k-wind'), t('ui.wind'));
    set($('v-wind'), view.wind);
    $('stat-wind').hidden = view.wind === null;
    setDay($('day0'), view.days[0] || { label: '', icon: 'unknown', temps: '–', snow: '–', wind: '–' });
    setDay($('day1'), view.days[1] || { label: '', icon: 'unknown', temps: '–', snow: '–', wind: '–' });
  }

  phonebox.on('push', render);
  phonebox.on('options', function () { render(phonebox.data && phonebox.data.push); });
  phonebox.on('lang', function () { render(phonebox.data && phonebox.data.push); });
  render(phonebox.data && phonebox.data.push);
})();
