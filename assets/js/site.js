/* Portfolio site behaviour: theme toggle, header, project filters, scroll reveal. */
(function () {
  var root = document.documentElement;
  root.classList.remove('no-js');

  function store(key, value) {
    try {
      if (value === undefined) return localStorage.getItem(key);
      localStorage.setItem(key, value);
    } catch (e) { return null; }
  }

  /* Theme toggle */
  var toggle = document.getElementById('theme-toggle');
  function paintIcon() {
    if (!toggle) return;
    var light = root.getAttribute('data-theme') === 'light';
    toggle.innerHTML = light ? '<i class="bi bi-moon-stars"></i>' : '<i class="bi bi-sun"></i>';
    var fr = root.lang === 'fr';
    toggle.setAttribute('aria-label', light ? (fr ? 'Passer au thème sombre' : 'Switch to dark theme') : (fr ? 'Passer au thème clair' : 'Switch to light theme'));
  }
  if (toggle) {
    paintIcon();
    toggle.addEventListener('click', function () {
      var next = root.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
      root.setAttribute('data-theme', next);
      store('theme', next);
      paintIcon();
    });
  }

  /* Header: stronger once scrolled, reading-progress line, current page kept in view */
  var header = document.querySelector('.site-header');
  var nav = document.getElementById('nav');
  if (header) {
    var bar = document.createElement('div');
    bar.className = 'scroll-progress';
    bar.setAttribute('aria-hidden', 'true');
    header.appendChild(bar);
    var onScroll = function () {
      var max = document.documentElement.scrollHeight - window.innerHeight;
      header.classList.toggle('scrolled', window.scrollY > 10);
      bar.style.transform = 'scaleX(' + (max > 0 ? Math.min(1, window.scrollY / max) : 0) + ')';
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    onScroll();
  }
  if (nav) {
    // on narrow screens the link row scrolls sideways: fade its edge while more links are hidden
    var fade = function () {
      nav.classList.toggle('more-left', nav.scrollLeft > 4);
      nav.classList.toggle('more-right', nav.scrollLeft + nav.clientWidth < nav.scrollWidth - 4);
    };
    var current = nav.querySelector('[aria-current="page"]');
    if (current && nav.scrollWidth > nav.clientWidth) {
      nav.scrollLeft += current.getBoundingClientRect().left - nav.getBoundingClientRect().left - (nav.clientWidth - current.offsetWidth) / 2;
    }
    nav.addEventListener('scroll', fade, { passive: true });
    window.addEventListener('resize', fade);
    window.addEventListener('load', fade);
    fade();
  }

  /* Project filters */
  var filterBar = document.querySelector('.filters');
  if (filterBar) {
    var items = document.querySelectorAll('[data-tags]');
    filterBar.addEventListener('click', function (e) {
      var btn = e.target.closest('button[data-filter]');
      if (!btn) return;
      var f = btn.getAttribute('data-filter');
      filterBar.querySelectorAll('button').forEach(function (b) {
        b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
      });
      items.forEach(function (el) {
        var tags = el.getAttribute('data-tags').split(' ');
        el.classList.toggle('is-hidden', f !== 'all' && tags.indexOf(f) === -1);
      });
    });
  }

  /* Scroll reveal */
  var reveals = document.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); }
      });
    }, { rootMargin: '0px 0px -8% 0px' });
    reveals.forEach(function (el) { io.observe(el); });
  } else {
    reveals.forEach(function (el) { el.classList.add('in'); });
  }


  /* Live open-source stats (data/opensource.json, refreshed daily by a GitHub Action).
     The pages ship with static values, so nothing breaks if this fetch fails. */
  (function () {
    var targets = document.querySelectorAll('[data-stat], [data-pr], [data-updated]');
    if (!targets.length || !window.fetch) return;
    var fr = root.lang === 'fr';
    var labels = fr ? { merged: 'Fusionnée', open: 'Ouverte', closed: 'Fermée' }
                    : { merged: 'Merged', open: 'Open', closed: 'Closed' };
    fetch((fr ? '../' : '') + 'data/opensource.json', { cache: 'no-cache' })
      .then(function (r) { return r.ok ? r.json() : Promise.reject(); })
      .then(function (d) {
        document.querySelectorAll('[data-stat]').forEach(function (el) {
          var v = d.totals && d.totals[el.getAttribute('data-stat')];
          if (typeof v === 'number') el.textContent = v;
        });
        document.querySelectorAll('[data-pr]').forEach(function (el) {
          // one badge may cover several pull requests (space separated)
          var all = el.getAttribute('data-pr').split(' ').map(function (k) { return d.prs && d.prs[k]; });
          if (all.some(function (s) { return !s; })) return;
          var st = all.indexOf('open') > -1 ? 'open' : all.indexOf('merged') > -1 ? 'merged' : 'closed';
          if (!labels[st]) return;
          el.className = 'pill ' + st;
          el.textContent = labels[st];
        });
        addAdvisories(d.advisories || []);
        listRepos(d.repos || []);
        document.querySelectorAll('[data-updated]').forEach(function (el) {
          if (!d.updated) return;
          var dt = new Date(d.updated + 'T12:00:00');
          el.textContent = dt.toLocaleDateString(fr ? 'fr-CA' : 'en-CA', { day: 'numeric', month: 'long', year: 'numeric' });
        });
      })
      .catch(function () { /* keep the static values */ });
  })();

  /* Elements built from the data file use textContent only: the text comes from GitHub. */
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  }

  function link(href, text, cls) {
    var a = el('a', cls, text);
    a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer';
    return a;
  }

  /* Cards for newly published advisories that the page does not already describe. */
  function addAdvisories(list) {
    var box = document.querySelector('[data-advisory-list]');
    if (!box) return;
    var fr = root.lang === 'fr';
    var levels = fr ? { low: 'Faible', medium: 'Modérée', high: 'Élevée', critical: 'Critique' }
                    : { low: 'Low', medium: 'Moderate', high: 'High', critical: 'Critical' };
    list.forEach(function (a) {
      if (!/^GHSA-[\w-]+$/.test(a.id) || String(a.url).indexOf('https://github.com/') !== 0) return;
      if (box.querySelector('[data-advisory="' + a.id + '"]')) return;
      var card = el('article', 'card');
      card.setAttribute('data-advisory', a.id);
      var tags = el('div');
      tags.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap';
      tags.appendChild(el('span', 'pill pub', (levels[a.severity] || a.severity || '') + (a.cvss ? ' · CVSS ' + a.cvss : '')));
      (a.cwes || []).forEach(function (c) { tags.appendChild(el('span', 'pill closed', c)); });
      var foot = el('div', 'card-foot');
      foot.appendChild(link(a.url, a.id, 'link'));
      card.appendChild(tags);
      card.appendChild(el('h3', 'mt-2', a.summary));
      card.appendChild(el('p', 'small', a.repo + ' · ' + new Date(a.published + 'T12:00:00')
        .toLocaleDateString(fr ? 'fr-CA' : 'en-CA', { day: 'numeric', month: 'long', year: 'numeric' })));
      card.appendChild(foot);
      box.appendChild(card);
    });
  }

  /* Every public project with a merged pull request, new ones included. */
  function listRepos(list) {
    var body = document.querySelector('[data-repo-list]');
    if (!body || !list.length) return;
    list.forEach(function (r) {
      if (!/^[\w.-]+\/[\w.-]+$/.test(r.repo)) return;
      var tr = el('tr'), name = el('td', 'repo');
      name.appendChild(link('https://github.com/' + r.repo + '/pulls?q=is%3Apr+author%3Apriyavrat7', r.repo));
      tr.appendChild(name);
      tr.appendChild(el('td', '', String(r.merged)));
      tr.appendChild(el('td', '', String(r.open)));
      body.appendChild(tr);
    });
    body.closest('section').hidden = false;
  }

  /* Print resume */
  var printBtn = document.getElementById('print-resume');
  if (printBtn) printBtn.addEventListener('click', function () { window.print(); });
})();
