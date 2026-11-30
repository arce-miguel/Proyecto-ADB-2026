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

var EM = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function rules(v) {
  return {
    len: v.length >= 8,
    up: /[A-ZÁÉÍÓÚÑ]/.test(v),
    num: /\d/.test(v)
  };
}

function strong(v) {
  var q = rules(v);
  return q.len && q.up && q.num;
}

var V = {
  user: function (v) {
    if (!v) return 'Usuario requerido';
    if (v.indexOf('@') > -1 && !EM.test(v)) return 'Correo no válido';
  },
  pass: function (v) {
    if (!v) return 'Contraseña requerida';
  },
  email: function (v) {
    if (!v) return 'Correo requerido';
    if (!EM.test(v)) return 'Correo no válido';
  },
  name: function (v) {
    if (!v) return 'Nombre requerido';
  },
  uname: function (v) {
    if (!v) return 'Usuario requerido';
    if (!/^[\w.]{4,}$/.test(v)) return 'Mínimo 4 caracteres: letras, números, punto o guion bajo';
  },
  npass: function (v) {
    if (!v) return 'Contraseña requerida';
    if (!strong(v)) return 'La contraseña no cumple los requisitos';
  },
  conf: function (v, f) {
    if (!v) return 'Confirma tu contraseña';
    if (v !== f.querySelector('[data-v="npass"]').value) return 'Las contraseñas no coinciden';
  }
};

var OK = {
  'f-login': 'Los datos son válidos. El inicio de sesión aún no está conectado al sistema.',
  'f-registro': 'Registro válido. La creación de cuentas aún no está conectada al sistema.',
  'f-recuperar': 'Si el correo está registrado, recibirás las instrucciones para restablecer tu contraseña.'
};

function check(i) {
  var raw = /pass|conf/.test(i.dataset.v),
    m = V[i.dataset.v](raw ? i.value : i.value.trim(), i.form);
  $(i.id + '-e').textContent = m || '';
  i.setAttribute('aria-invalid', m ? 'true' : 'false');
  return !m;
}

function paint(v) {
  var q = rules(v);
  document.querySelectorAll('#r-rules li').forEach(function (li) {
    li.classList.toggle('ok', q[li.dataset.r]);
  });
}

document.querySelectorAll('form').forEach(function (f) {
  var note = f.querySelector('.note');
  f.querySelectorAll('[data-v]').forEach(function (i) {
    i.addEventListener('blur', function () {
      if (i.value !== '') check(i);
    });
    i.addEventListener('input', function () {
      note.hidden = true;
      if (i.dataset.v === 'npass') {
        paint(i.value);
        var c = $('r-conf');
        if (c.value !== '') check(c);
      }
      if (i.getAttribute('aria-invalid') === 'true') check(i);
    });
  });

  f.addEventListener('submit', function (e) {
    e.preventDefault();
    var bad = null;
    f.querySelectorAll('[data-v]').forEach(function (i) {
      if (!check(i) && !bad) bad = i;
    });
    if (bad) {
      note.hidden = true;
      bad.focus();
      return;
    }
    note.textContent = OK[f.id];
    note.hidden = false;
  });
});

document.querySelectorAll('.eye').forEach(function (b) {
  b.addEventListener('click', function () {
    var i = $(b.dataset.for),
      show = i.type === 'password';
    i.type = show ? 'text' : 'password';
    b.textContent = show ? 'Ocultar' : 'Mostrar';
    b.setAttribute('aria-pressed', show ? 'true' : 'false');
  });
});

var VIEWS = ['login', 'recuperar', 'registro'],
  TT = {
    login: 'Iniciar sesión',
    recuperar: 'Recuperar contraseña',
    registro: 'Crear cuenta'
  };

function route(clean) {
  var h = (location.hash || '#login').slice(1);
  if (VIEWS.indexOf(h) < 0) h = 'login';
  VIEWS.forEach(function (n) {
    $('v-' + n).hidden = n !== h;
  });
  document.title = TT[h] + ' · Panel de servidores';
  if (clean) {
    document.querySelectorAll('.err').forEach(function (e) {
      e.textContent = '';
    });
    document.querySelectorAll('[data-v]').forEach(function (i) {
      i.setAttribute('aria-invalid', 'false');
    });
    document.querySelectorAll('.note').forEach(function (n) {
      n.hidden = true;
    });
    var first = document.querySelector('#v-' + h + ' input');
    if (first) first.focus();
  }
}

window.addEventListener('hashchange', function () {
  route(true);
});

route(false);
