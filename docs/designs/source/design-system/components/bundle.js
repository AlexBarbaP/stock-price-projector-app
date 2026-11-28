/* ETF Sell Planner preview helpers: number/date formatting (English UI, Dutch number format) and line icons.
   Not shipped to the app: the frontend formats with the same rules in src/lib/format.ts and uses lucide-react icons. */
(function () {
  var MONTHS = ['jan', 'feb', 'mrt', 'apr', 'mei', 'jun', 'jul', 'aug', 'sep', 'okt', 'nov', 'dec'];
  var MINUS = '−';
  var NBSP = ' ';
  function grp(n, dp, maxDp) {
    var s = new Intl.NumberFormat('nl-NL', { minimumFractionDigits: dp, maximumFractionDigits: maxDp == null ? dp : maxDp, useGrouping: true }).format(Math.abs(n));
    return s;
  }
  var fmt = {
    /* € 1.234,56 ; negative: −€ 412,00 */
    eur: function (v) { return (v < 0 ? MINUS : '') + '€' + NBSP + grp(v, 2); },
    /* +€ 412,00 / −€ 412,00 / € 0,00 : signed change, never colour alone */
    eurSigned: function (v) { return (v > 0 ? '+' : v < 0 ? MINUS : '') + '€' + NBSP + grp(v, 2); },
    /* € 98,40 ; up to 4 dp when the source has them: € 98,4125 */
    price: function (v, maxDp) { return '€' + NBSP + grp(v, 2, maxDp == null ? 4 : maxDp); },
    /* whole shares: 1.240 */
    shares: function (n) { return grp(n, 0); },
    /* 6,04% */
    pct: function (v, dp) { return (v < 0 ? MINUS : '') + grp(v, dp == null ? 1 : dp) + '%'; },
    /* +1,8% / −0,4% */
    pctSigned: function (v, dp) { return (v > 0 ? '+' : v < 0 ? MINUS : '') + grp(v, dp == null ? 1 : dp) + '%'; },
    /* +47 / −12 / 0 : valuation score */
    score: function (v) { return (v > 0 ? '+' : v < 0 ? MINUS : '') + Math.abs(Math.round(v)); },
    /* 21 nov 2026 */
    date: function (d) { d = new Date(d); return d.getDate() + ' ' + MONTHS[d.getMonth()] + ' ' + d.getFullYear(); },
    /* 21 nov */
    dateShort: function (d) { d = new Date(d); return d.getDate() + ' ' + MONTHS[d.getMonth()]; },
    /* 21 nov, 18:35 */
    dateTime: function (d) { d = new Date(d); return d.getDate() + ' ' + MONTHS[d.getMonth()] + ', ' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); },
    /* dec 2026 */
    month: function (d) { d = new Date(d); return MONTHS[d.getMonth()] + ' ' + d.getFullYear(); },
    /* ×1,5 */
    factor: function (v) { return '×' + grp(v, v % 1 === 0 ? 0 : (String(v).split('.')[1] || '').length); },
    signClass: function (v) { return v > 0 ? 'gain' : v < 0 ? 'loss' : ''; }
  };
  /* 24×24 line icons in the lucide style (implementation: lucide-react, same names) */
  var P = {
    'layout-dashboard': '<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>',
    'wallet': '<path d="M19 7V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-3"/><path d="M3 7h16a2 2 0 0 1 2 2v3h-5a2 2 0 0 0 0 4h5"/>',
    'calendar-range': '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18M17 14h-6M13 18H7M7 14h.01M17 18h.01"/>',
    'calendar': '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    'upload': '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M17 8l-5-5-5 5M12 3v12"/>',
    'bell': '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
    'settings': '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    'log-out': '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
    'search': '<circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/>',
    'info': '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    'alert-triangle': '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><path d="M12 9v4M12 17h.01"/>',
    'alert-circle': '<circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/>',
    'check-circle': '<circle cx="12" cy="12" r="10"/><path d="M8 12l3 3 5-6"/>',
    'check': '<path d="M20 6L9 17l-5-5"/>',
    'x': '<path d="M18 6L6 18M6 6l12 12"/>',
    'chevron-down': '<path d="M6 9l6 6 6-6"/>',
    'chevron-up': '<path d="M18 15l-6-6-6 6"/>',
    'chevron-left': '<path d="M15 18l-6-6 6-6"/>',
    'chevron-right': '<path d="M9 18l6-6-6-6"/>',
    'chevrons-up-down': '<path d="M7 15l5 5 5-5M7 9l5-5 5 5"/>',
    'clock': '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    'table': '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18"/>',
    'line-chart': '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 6-6"/>',
    'target': '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    'tag': '<path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/><path d="M7 7h.01"/>',
    'refresh': '<path d="M21 12a9 9 0 0 1-15.5 6.3L3 16M3 12a9 9 0 0 1 15.5-6.3L21 8"/><path d="M21 3v5h-5M3 21v-5h5"/>',
    'file-text': '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M16 13H8M16 17H8M10 9H8"/>',
    'plus': '<path d="M12 5v14M5 12h14"/>',
    'more': '<circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/>',
    'arrow-right': '<path d="M5 12h14M12 5l7 7-7 7"/>',
    'pencil': '<path d="M17 3a2.85 2.85 0 0 1 4 4L7.5 20.5 2 22l1.5-5.5z"/>',
    'trash': '<path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
    'calendar-plus': '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18M12 14v6M9 17h6"/>',
    'server-off': '<path d="M7 2h13a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-5M2 2l20 20M5 10a2 2 0 0 1-2-2V4M6 14H4a2 2 0 0 0-2 2v4a2 2 0 0 0 2 2h16a2 2 0 0 0 1.4-.6"/>',
    'gauge': '<path d="M12 14l4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>'
  };
  function icon(name, extra) {
    return '<svg class="ep-i' + (extra ? ' ' + extra : '') + '" viewBox="0 0 24 24" aria-hidden="true">' + (P[name] || P.info) + '</svg>';
  }
  /* replaces every <i data-icon="name"></i> with its svg */
  function mountIcons(root) {
    var els = (root || document).querySelectorAll('i[data-icon]');
    for (var i = 0; i < els.length; i++) { els[i].outerHTML = icon(els[i].getAttribute('data-icon'), els[i].getAttribute('data-class')); }
  }
  /* deterministic pseudo-random numbers for fake data */
  function rng(seed) { var s = seed >>> 0; return function () { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
  window.EtfPlanner = { fmt: fmt, icon: icon, mountIcons: mountIcons, rng: rng, iconNames: Object.keys(P) };
  if (document.readyState !== 'loading') mountIcons(); else document.addEventListener('DOMContentLoaded', function () { mountIcons(); });
})();
