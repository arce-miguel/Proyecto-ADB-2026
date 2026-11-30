(function () {
  var r = document.documentElement,
    b = document.getElementById('tema');

  function set(t) {
    if (t === 'light') {
      r.setAttribute('data-theme', 'light');
    } else {
      r.removeAttribute('data-theme');
    }
    b.querySelector('span').textContent = t === 'light' ? 'Claro' : 'Oscuro';
    b.setAttribute('aria-pressed', t === 'light' ? 'true' : 'false');
    try {
      localStorage.setItem('tema2', t);
    } catch (e) {}
  }

  var s = 'dark';
  try {
    s = localStorage.getItem('tema2') || 'dark';
  } catch (e) {}
  set(s);

  b.addEventListener('click', function () {
    set(r.getAttribute('data-theme') === 'light' ? 'dark' : 'light');
  });
})();

var $ = function (i) {
  return document.getElementById(i);
};

var I = [
  {
    id: 'a',
    name: 'Instancia A',
    alias: 'Servidor de producción',
    inst: 'pg-prod-01',
    os: 'Ubuntu 22.04 LTS',
    engine: 'PostgreSQL',
    version: '16.2',
    ip: '192.168.1.1',
    host: 'srv-prod-01',
    proc: 'Intel Xeon · 8 núcleos',
    mem: '32 GB',
    storage: '500 GB SSD',
    start: '4 nov 2026, 08:14',
    hb: 'Hace 2 segundos',
    up: '10 días y 2 horas',
    mon: true,
    tags: ['Producción', 'Crítico'],
    alerts: [],
    errors: [],
    res: { cpu: 42, ram: 68, disk: 64 },
    pg: { cpu: 23, ram: 54, disk: 37 }
  },
  {
    id: 'b',
    name: 'Instancia B',
    alias: 'Servidor de analítica',
    inst: 'pg-an-02',
    os: 'Debian 12',
    engine: 'PostgreSQL',
    version: '15.6',
    ip: '192.168.1.20',
    host: 'srv-an-02',
    proc: 'AMD EPYC · 4 núcleos',
    mem: '16 GB',
    storage: '250 GB SSD',
    start: '3 nov 2026, 22:40',
    hb: 'Hace 5 segundos',
    up: '10 días y 11 horas',
    mon: true,
    tags: ['Datos confidenciales'],
    alerts: ['Disco por encima del 80 %'],
    errors: [
      'Deadlock detectado en la tabla ventas',
      'Conexión rechazada (límite de sesiones)',
      'Consulta cancelada por tiempo de espera'
    ],
    res: { cpu: 74, ram: 71, disk: 83 },
    pg: { cpu: 61, ram: 66, disk: 48 }
  },
  {
    id: 'c',
    name: 'Instancia C',
    alias: 'Servidor de pruebas',
    inst: 'pg-qa-03',
    os: 'Ubuntu 20.04 LTS',
    engine: 'PostgreSQL',
    version: '14.11',
    ip: '192.168.1.35',
    host: 'srv-qa-03',
    proc: 'Intel Xeon · 4 núcleos',
    mem: '8 GB',
    storage: '120 GB HDD',
    start: '28 oct 2026, 06:02',
    hb: 'Hace 3 días',
    up: '17 días y 4 horas',
    mon: false,
    tags: [],
    alerts: [],
    errors: [],
    res: { cpu: 12, ram: 30, disk: 92 },
    pg: { cpu: 5, ram: 22, disk: 40 }
  }
];

var M = [
  'Control de acceso',
  'Configuración',
  'Bases de datos',
  'Consultas optimizadas',
  'Respaldo y recuperación',
  'Alertas',
  'Recomendaciones',
  'Desempeño',
  'Errores severos',
  'Análisis de trazas',
  'Advertencias y predicciones',
  'Planeación de capacidad',
  'Clasificación de datos'
];

var QD = {
  server: 'Estado y recursos de cada instancia',
  'soon:Seguridad': 'Accesos y políticas',
  'soon:Puerta de enlace': 'Conexiones y puertos',
  'soon:Suscripción': 'Plan y licencias',
  'soon:Documentos': 'Informes y exportaciones'
};

var LB = { ok: 'Excelente', warn: 'Atención', bad: 'Crítico' };
var cur = I[0],
  vw = 'home',
  rec = ['inst:a', 'soon:Alertas', 'soon:Seguridad'];

function hl(s) {
  var fr = 100 - s.res.disk,
    f = [
      ['Alertas activas (' + s.alerts.length + ')', Math.min(30, s.alerts.length * 10)],
      ['Uso de CPU (' + s.res.cpu + ' %)', s.res.cpu > 80 ? 15 : s.res.cpu > 60 ? 5 : 0],
      ['Espacio libre (' + fr + ' %)', fr < 10 ? 25 : fr < 20 ? 12 : 0],
      ['Errores recientes (' + s.errors.length + ')', Math.min(15, s.errors.length * 3)]
    ];
  var p = f.reduce(function (a, x) {
    return a + x[1];
  }, 0);
  return { n: 100 - p, f: f };
}

function lv(n) {
  return n >= 85 ? 'ok' : n >= 65 ? 'warn' : 'bad';
}

function dc(s) {
  var l = lv(hl(s).n);
  return !s.mon ? 'off' : l === 'ok' ? '' : l;
}

function byId(v) {
  return I.filter(function (s) {
    return s.id === v;
  })[0];
}

function lab(k) {
  var p = k.split(':'),
    v = p.slice(1).join(':');
  return p[0] === 'inst' ? 'Servidor · ' + byId(v).name : p[0] === 'soon' ? v : 'Inicio';
}

function bars(id, o) {
  $(id).innerHTML = [
    ['CPU', 'cpu', 'g'],
    ['RAM', 'ram', 'b'],
    ['Disco', 'disk', 'y']
  ]
    .map(function (r) {
      return `<div class='res'><label>${r[0]}</label><div class='track'><i class='${r[2]}' style='width:${o[r[1]]}%'></i></div><em>${o[r[1]]}%</em></div>`;
    })
    .join('');
}

function lst(id, a, e) {
  $(id).innerHTML = a.length
    ? a
        .map(function (x) {
          return '<li>' + x + '</li>';
        })
        .join('')
    : `<li class='empty'>${e}</li>`;
}

function tc(t) {
  return t === 'Producción'
    ? 't-prod'
    : t === 'Crítico'
    ? 't-crit'
    : t === 'Datos confidenciales'
    ? 't-conf'
    : '';
}

function tags() {
  var el = $('tags');
  el.innerHTML = '';
  cur.tags.forEach(function (t, i) {
    var s = document.createElement('span');
    s.className = 'tag ' + tc(t);
    s.textContent = t;
    var b = document.createElement('button');
    b.type = 'button';
    b.textContent = '×';
    b.setAttribute('aria-label', 'Quitar etiqueta ' + t);
    b.onclick = function () {
      cur.tags.splice(i, 1);
      tags();
    };
    s.appendChild(b);
    el.appendChild(s);
  });

  var a = document.createElement('button');
  a.type = 'button';
  a.className = 'tag add';
  a.textContent = '+ Agregar etiqueta';
  a.onclick = function () {
    var n = document.createElement('input'),
      d = 0;
    n.className = 'taginp';
    n.placeholder = 'Nueva etiqueta';
    n.setAttribute('list', 'tag-sug');
    n.setAttribute('aria-label', 'Nueva etiqueta');
    function end(ok) {
      if (d) return;
      d = 1;
      var v = n.value.trim();
      if (ok && v && cur.tags.indexOf(v) < 0) cur.tags.push(v);
      tags();
    }
    n.onkeydown = function (e) {
      if (e.key === 'Enter') end(true);
      if (e.key === 'Escape') end(false);
    };
    n.onblur = function () {
      end(true);
    };
    el.replaceChild(n, a);
    n.focus();
  };
  el.appendChild(a);
}

function favs() {
  $('favs').innerHTML = I.map(function (s) {
    return `<a href='#' data-go='inst:${s.id}'${
      vw === 'server' && cur.id === s.id ? ` class='on'` : ''
    }><span class='dot ${dc(s)}'></span>${s.name}</a>`;
  }).join('');
}

function fill() {
  var s = cur,
    h = hl(s),
    l = lv(h.n);
  $('s-name').textContent = s.alias;
  document.querySelectorAll('[data-f]').forEach(function (e) {
    var k = e.getAttribute('data-f');
    e.textContent =
      k === 'mon'
        ? s.mon
          ? 'Activo'
          : 'En pausa'
        : k === 'hb' && !s.mon
        ? 'Monitoreo en pausa'
        : s[k];
  });
  $('g-n').textContent = h.n;
  $('g-arc').setAttribute('stroke-dasharray', h.n + ' 100');
  $('g-l').textContent = LB[l];
  $('g-svg').setAttribute('aria-label', 'Health score ' + h.n);
  $('g-calc').innerHTML =
    h.f
      .map(function (x) {
        return `<div class='row'><span>${x[0]}</span><b>${x[1] ? '−' + x[1] : '0'}</b></div>`;
      })
      .join('') +
    '<small>Puntaje = 100 menos las penalizaciones por alertas, CPU, espacio libre y errores.</small>';

  var m = $('mon');
  m.classList.toggle('paused', !s.mon);
  m.setAttribute('aria-pressed', s.mon ? 'true' : 'false');
  $('mon-t').textContent = s.mon ? 'Monitoreo activo' : 'Monitoreo en pausa';

  bars('res-s', s.res);
  bars('res-p', s.pg);
  $('al-n').textContent = s.alerts.length;
  $('er-n').textContent = s.errors.length;
  lst('al-l', s.alerts, 'Sin alertas activas');
  lst('er-l', s.errors, 'Sin errores en las últimas 24 h');
  tags();
  favs();
}

function home() {
  $('inst-list').innerHTML = I.map(function (s) {
    var n = hl(s).n;
    return `<button class='irow' data-go='inst:${s.id}'><span class='dot ${dc(
      s
    )}'></span><span class='i-n'><b>${s.name}</b><small>${s.alias} · ${s.engine} ${s.version}${
      s.mon ? '' : ' · en pausa'
    }</small></span><span class='badge ${lv(n)}'>${n}</span></button>`;
  }).join('');

  $('recents').innerHTML = rec
    .map(function (k) {
      return `<button class='irow' data-go='${k}'><span class='i-n'><b>${lab(
        k
      )}</b><small>${k.indexOf('inst:') === 0 ? 'Servidores' : 'Módulo'}</small></span></button>`;
    })
    .join('');
}

function go(k) {
  var p = k.split(':'),
    t = p[0],
    v = p.slice(1).join(':');
  if (t === 'server') return go('inst:' + cur.id);
  var view = t === 'inst' ? 'server' : t;
  ['home', 'server', 'soon'].forEach(function (x) {
    $('v-' + x).hidden = x !== view;
  });
  vw = view;
  if (t === 'inst') {
    cur = byId(v);
    fill();
  }
  if (t === 'soon') $('soon-t').textContent = v;
  if (t === 'home') home();
  else rec = [k].concat(rec.filter(function (x) {
    return x !== k;
  })).slice(0, 5);
  favs();
  document.querySelectorAll('aside nav a').forEach(function (a) {
    var g = a.getAttribute('data-go');
    a.classList.toggle('on', g === k || (g === 'server' && t === 'inst'));
  });
  window.scrollTo(0, 0);
}

$('mods').innerHTML = M.map(function (m) {
  return `<a href='#' data-go='soon:${m}'>${m}</a>`;
}).join('');

$('quick').innerHTML = Object.keys(QD)
  .map(function (k) {
    var a = document.querySelector(`aside nav a[data-go='${k}']`);
    return `<button class='qc' data-go='${k}'>${a.querySelector('svg').outerHTML}<b>${a.textContent.trim()}</b><small>${QD[k]}</small></button>`;
  })
  .join('');

$('mon').onclick = function () {
  cur.mon = !cur.mon;
  fill();
};

document.addEventListener('click', function (e) {
  var a = e.target.closest('[data-go]');
  if (a) {
    e.preventDefault();
    go(a.getAttribute('data-go'));
  }
});

fill();
go('home');
