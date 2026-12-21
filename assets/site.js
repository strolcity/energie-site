/* Bandeau de navigation commun : à modifier ici pour toutes les pages à la fois. */
(function(){
  var I = {
    home:'<svg viewBox="0 0 24 24"><path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v10h13V10"/><path d="M10 20v-5h4v5"/></svg>',
    bilan:'<svg viewBox="0 0 24 24"><path d="M5 20V12M10 20V6M15 20v-9M20 20V9"/><path d="M3 20.5h18"/></svg>',
    scen:'<svg viewBox="0 0 24 24"><circle cx="6" cy="5.5" r="2"/><circle cx="18" cy="5.5" r="2"/><circle cx="12" cy="18.5" r="2"/><path d="M6 7.5v2.5c0 2 2.5 3 6 3s6-1 6-3V7.5M12 13v3.5"/></svg>',
    min:'<svg viewBox="0 0 24 24"><path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/></svg>',
    reac:'<svg viewBox="0 0 24 24"><path d="M7.5 21c.9-3.6.9-6.2-.2-9.2.1-3.9 1.7-6.7 2.9-8.8h3.6c1.2 2.1 2.8 4.9 2.9 8.8-1.1 3-1.1 5.6-.2 9.2z"/><path d="M3 21h18"/></svg>',
    pointe:'<svg viewBox="0 0 24 24"><path d="M3 17l4-6 4 3 4-8 4 5"/><path d="M3 21h18"/></svg>',
    elec:'<svg viewBox="0 0 24 24"><path d="M13 2 5 13h5l-2 9 9-12h-5z"/></svg>'
    simu:'<svg viewBox="0 0 24 24"><path d="M4 17l4-6 4 3 4-8 4 5"/><path d="M3 21h18"/><circle cx="12" cy="5" r="1.5"/></svg>',
  };
  var pages = [
    ['index.html','Accueil',I.home,'#3a4fb5'],
    ['bilan.html','Le bilan',I.bilan,'#00a6dd'],
    ['scenarios.html','Les scénarios',I.scen,'#e08a2e'],
    ['pointe.html','Le soir à 19 h',I.pointe,'#b5483a'],
    ['electrification.html','Électrification',I.elec,'#2e7d4f'],
    ['moi-ministre.html','Moi, ministre',I.min,'#8a3f9a'],
    ['ministre.html','Un réacteur en moins',I.reac,'#c99a10'],
    ['simulateur.html','Le simulateur',I.simu,'#6e2c7b'],
  ];
  var cur = location.pathname.split('/').pop() || 'index.html';
  var h = document.createElement('header'); h.className = 'topnav';
  h.innerHTML = '<nav aria-label="Navigation principale">' + pages.map(function(p){
    return '<a href="' + p[0] + '" style="--c:' + p[3] + '"' + (cur === p[0] ? ' aria-current="page"' : '') + '><span class="ic">' + p[2] + '</span><span>' + p[1] + '</span></a>';
  }).join('') + '</nav>';
  document.body.insertBefore(h, document.body.firstChild);
})();