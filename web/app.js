/* ¿Cuánto tarda mi barrio? — lógica de la página. Sin dependencias. */
(function () {
  "use strict";

  var $ = function (s, r) { return (r || document).querySelector(s); };
  var D = { ciudad: null, barrios: [], distritos: [], mapa: null, calles: null };
  var porCod = {}, distPorCod = {};
  var E = { tipo: null, cod: null, plazo: 7, grupo: -1, medida: "dif", calle: null, todos: false, zoom: false };
  var MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  var ESCALA = ["#8f3f04", "#c8691c", "#e9a66b", "#f6dcc0", "#ecebe6", "#c9dcf0", "#8fb8e0", "#4c8cc9", "#1f5fa8"];
  var CORTES = [-15, -10, -5, -2, 2, 5, 10, 15];
  var SECUENCIAL = ["#eef3f9", "#cfdff0", "#a5c4e3", "#72a2d2", "#437fbd", "#1f5fa8", "#123c6c"];

  /* ---------- utilidades ---------- */
  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function clave(s) {
    return String(s).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/-/g, " ").replace(/\s+/g, " ").trim();
  }
  var VACIAS = { calle: 1, c: 1, cl: 1, "c/": 1, avenida: 1, avda: 1, av: 1, avd: 1, paseo: 1, plaza: 1, pza: 1, pz: 1, plazuela: 1, glorieta: 1, gta: 1, ronda: 1, camino: 1, carretera: 1, ctra: 1, travesia: 1, pasaje: 1, costanilla: 1, cuesta: 1, callejon: 1, p: 1, barrio: 1, de: 1, del: 1, la: 1, las: 1, los: 1, el: 1 };
  var PARTICULAS = { de: 1, del: 1, la: 1, las: 1, los: 1, el: 1, y: 1 };
  var CLASES = { calle: "calle", c: "calle", cl: "calle", "c/": "calle", avenida: "avenida", avda: "avenida", av: "avenida", avd: "avenida", paseo: "paseo", p: "paseo", plaza: "plaza", pza: "plaza", pz: "plaza", glorieta: "glorieta", gta: "glorieta", ronda: "ronda", camino: "camino", carretera: "carretera", ctra: "carretera", travesia: "travesia", pasaje: "pasaje" };
  /* nombres con los que la gente conoce una zona que no es un barrio oficial */
  var POPULARES = [["lavapies", "Lavapiés", "Embajadores"], ["malasana", "Malasaña", "Universidad"], ["chueca", "Chueca", "Justicia"], ["latina", "La Latina", "Palacio"], ["huertas", "Huertas", "Cortes"], ["letras", "Barrio de las Letras", "Cortes"], ["sanchinarro", "Sanchinarro", "Valdefuentes"], ["tablas", "Las Tablas", "Valverde"], ["elipa", "La Elipa", "Ventas"]];
  var ABREV = { dr: "doctor", dra: "doctora", sta: "santa", sto: "santo", gral: "general", ntra: "nuestra", sra: "senora", pte: "puente", fco: "francisco", ma: "maria" };
  /* clave para buscar: sin tildes, sin puntos, sin clase de vía ni «de», «del», «la»… al principio */
  function claveBusca(s) {
    var p = clave(String(s).replace(/['’`´]/g, "").replace(/[.,º]/g, " ")).split(" ").map(function (w) { return ABREV[w] || w; });
    while (p.length > 1 && VACIAS[p[0]]) p.shift();
    /* el número del portal no hace falta: «Alcalá 100», «Alcalá, 100 bis», «s/n» */
    while (p.length > 1 && /^(\d+[a-z]?|bis|s\/n)$/.test(p[p.length - 1])) p.pop();
    return p.join(" ");
  }
  /* letras que hay que cambiar, añadir, quitar o cambiar de sitio para pasar de a a b; max + 1 si son más de max */
  function distancia(a, b, max) {
    if (Math.abs(a.length - b.length) > max) return max + 1;
    var antes = null, prev = [], cur, i, j;
    for (j = 0; j <= b.length; j++) prev[j] = j;
    for (i = 1; i <= a.length; i++) {
      cur = [i];
      for (j = 1; j <= b.length; j++) {
        var v = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        if (antes && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) v = Math.min(v, antes[j - 2] + 1);
        cur[j] = v;
      }
      antes = prev; prev = cur;
    }
    return Math.min(prev[b.length], max + 1);
  }
  /* erratas que se perdonan en una palabra escrita: ninguna si es corta, una desde 4 letras, dos desde 7 */
  function tolera(k) { return k.length >= 7 ? 2 : k.length >= 4 ? 1 : 0; }
  /* lo poco que se parece la palabra escrita k al principio de alguna de las palabras (0 = empieza igual);
     la b y la v cuentan como la misma letra («gran bia», «balverde») */
  function parecido(k, palabras) {
    var max = tolera(k), mejor = max + 1;
    k = k.replace(/b/g, "v");
    for (var x = 0; x < palabras.length && mejor > 0; x++) {
      var w = palabras[x].replace(/b/g, "v");
      if (w.indexOf(k) === 0) { mejor = 0; break; }
      if (!max) continue;
      for (var L = k.length - 1; L <= k.length + 1; L++) {
        if (L < 1 || L > w.length) continue;
        var d = distancia(k, w.slice(0, L), max);
        if (d < mejor) mejor = d;
      }
    }
    return mejor;
  }
  function num(n, d) {
    if (n === null || n === undefined || isNaN(n)) return "–";
    return Number(n).toLocaleString("es-ES", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0, useGrouping: "always" });
  }
  function pct(n, d) { return n === null || n === undefined ? "–" : num(n, d === undefined ? 0 : d) + " %"; }
  function signo(n, d) {
    if (n === null || n === undefined) return "–";
    var r = Number(n).toFixed(d === undefined ? 1 : d);
    if (Number(r) === 0) return "0";
    return (n > 0 ? "+" : "−") + num(Math.abs(n), d === undefined ? 1 : d);
  }
  function dias(d) {
    if (d === null || d === undefined) return null;
    if (d < 1) { var h = Math.max(1, Math.round(d * 24)); return h + (h === 1 ? " hora" : " horas"); }
    if (d < 10) return num(d, 1) + " días";
    return num(d, 0) + " días";
  }
  function fecha(iso) {
    var p = iso.split("-");
    return Number(p[2]) + " de " + ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"][Number(p[1]) - 1] + " de " + p[0];
  }
  function titulo(s) {
    var min = { de: 1, del: 1, la: 1, las: 1, los: 1, el: 1, y: 1 };
    return String(s).toLowerCase().split(" ").map(function (w, i) {
      return (i > 0 && min[w]) ? w : w.charAt(0).toUpperCase() + w.slice(1);
    }).join(" ");
  }
  function entidad() { return E.tipo === "d" ? distPorCod[E.cod] : E.tipo === "b" ? porCod[E.cod] : null; }
  function campos(p) { return p === 7 ? { p: "p7", e: "e7", d: "d7", i: "d7i", s: "d7s" } : { p: "p30", e: "e30", d: "d30", i: "d30i", s: "d30s" }; }
  function color(v) {
    if (v === null || v === undefined) return "#d5d2ca";
    for (var i = 0; i < CORTES.length; i++) if (v < CORTES[i]) return ESCALA[i];
    return ESCALA[ESCALA.length - 1];
  }
  function colorSec(v, min, max) {
    if (v === null || v === undefined) return "#d5d2ca";
    var t = max > min ? (v - min) / (max - min) : 0.5;
    return SECUENCIAL[Math.max(0, Math.min(SECUENCIAL.length - 1, Math.floor(t * SECUENCIAL.length)))];
  }
  /* valores de un barrio para el grupo y plazo activos: {n, p, e, d, med} */
  function valores(b, grupo, plazo) {
    if (grupo < 0) {
      var c = campos(plazo);
      return { n: b.n, p: b[c.p], e: b[c.e], d: b[c.d], i: b[c.i], s: b[c.s], med: b.med };
    }
    var g = b.g[grupo];
    if (!g) return null;
    var p = plazo === 7 ? g[1] : g[3], e = plazo === 7 ? g[2] : g[4];
    return { n: g[0], p: p, e: e, d: (p === null || e === null) ? null : Math.round((p - e) * 10) / 10, med: g[5] };
  }

  /* ---------- carga ---------- */
  function json(u) { return fetch(u).then(function (r) { if (!r.ok) throw new Error(u); return r.json(); }); }

  Promise.all([json("datos/ciudad.json"), json("datos/barrios.json"), json("datos/mapa.json")]).then(function (r) {
    D.ciudad = r[0]; D.barrios = r[1].barrios; D.distritos = r[1].distritos; D.mapa = r[2];
    D.barrios.forEach(function (b) { porCod[b.c] = b; b.k = claveBusca(b.nombre); });
    D.distritos.forEach(function (d) { distPorCod[d.c] = d; d.k = claveBusca(d.nombre); });
    leeHash();
    pintaCiudad();
    preparaControles();
    pintaTodo();
    if (E.tipo) $("#barrio").scrollIntoView({ block: "start" });
    window.addEventListener("hashchange", function () {
      if (location.hash.indexOf("=") < 0) return; /* enlaces internos (#mapa…) no cambian el estado */
      var antes = [E.tipo, E.cod, E.plazo, E.grupo].join();
      E.tipo = null; E.cod = null; E.plazo = 7; E.grupo = -1;
      leeHash();
      if ([E.tipo, E.cod, E.plazo, E.grupo].join() === antes) return;
      E.calle = null;
      $("#sel-grupo").value = String(E.grupo);
      document.querySelectorAll('input[name="plazo"]').forEach(function (r) { r.checked = Number(r.value) === E.plazo; });
      pintaTodo();
    });
  }).catch(function () {
    $("#ficha").innerHTML = '<p class="vacio" role="alert">No se han podido cargar los datos. Recarga la página.</p>';
  });

  function cargaCalles() {
    if (D.calles || cargaCalles.p) return cargaCalles.p;
    cargaCalles.p = json("datos/calles.json").then(function (c) {
      D.calles = c.map(function (x) {
        return { nombre: x[0], barrios: x[1], n: x[2], p7: x.length > 3 ? x[3] : null, p30: x.length > 4 ? x[4] : null, k: claveBusca(x[0]), w: claveBusca(x[0]).split(" "), cl: clave(x[0]).split(" ")[0] };
      });
    }).catch(function () { D.calles = []; });
    return cargaCalles.p;
  }

  /* ---------- estado en la URL ---------- */
  function leeHash() {
    var h = location.hash.replace(/^#/, "");
    h.split("&").forEach(function (kv) {
      var p = kv.split("=");
      if (p[0] === "b" && porCod[Number(p[1])]) { E.tipo = "b"; E.cod = Number(p[1]); }
      if (p[0] === "d" && distPorCod[Number(p[1])]) { E.tipo = "d"; E.cod = Number(p[1]); }
      if (p[0] === "plazo" && (p[1] === "7" || p[1] === "30")) E.plazo = Number(p[1]);
      if (p[0] === "tipo" && D.ciudad.grupos[Number(p[1])]) E.grupo = Number(p[1]);
    });
  }
  function escribeHash() {
    var p = [];
    if (E.tipo) p.push(E.tipo + "=" + E.cod);
    if (E.plazo !== 7) p.push("plazo=" + E.plazo);
    if (E.grupo >= 0) p.push("tipo=" + E.grupo);
    try { history.replaceState(null, "", p.length ? "#" + p.join("&") : location.pathname + location.search); } catch (e) { /* sin historial */ }
  }

  /* ---------- cabecera ---------- */
  function pintaCiudad() {
    var c = D.ciudad, m = c.meta;
    $("#c-n").textContent = num(m.avisos);
    $("#c-p7").textContent = pct(c.ciudad.p7);
    $("#c-p30").textContent = pct(c.ciudad.p30);
    $("#c-med").textContent = dias(c.ciudad.mediana);
    $("#c-nota").textContent = "Porcentajes sobre los " + num(m.comparables) + " avisos de los " + m.n_subs + " tipos cuyo cierre se anota de forma fiable. Contando todos los avisos: " + pct(c.todos.p7) + " en una semana y " + pct(c.todos.p30) + " en 30 días.";
    $("#m-universo").innerHTML = "<strong>Universo:</strong> los " + num(m.avisos) + " avisos recibidos del " + fecha(m.primera_recepcion) +
      " al " + fecha(m.corte) + ". De ellos, " + num(m.con_resolucion) + " tienen resolución registrada y " + num(m.sin_resolucion) + " no.";
    $("#m-fuera").innerHTML = "<strong>Tipos que no se comparan.</strong> " + m.n_subs_fuera + " tipos (" + num(m.fuera) + " avisos) quedan fuera de todas las comparaciones porque su cierre no se anota de forma fiable en este fichero: o menos del 25 % tiene resolución registrada en toda Madrid, o en tres o más distritos no consta casi ninguna. Los mayores: " +
      c.excluidas.map(function (x) { return esc(x.nombre.toLowerCase()) + " (" + num(x.n) + " avisos, " + pct(x.pct) + " con resolución)"; }).join("; ") + ". Que no conste el cierre no significa que no se atiendan.";
    $("#m-umbral").textContent = num(m.umbral, 1);
    $("#m-subs").textContent = num(m.n_subs);
    $("#m-corte").textContent = "Datos descargados el " + fecha(m.fecha_descarga) + "; último aviso, " + fecha(m.corte) + ". Población a " + m.fecha_poblacion + "; renta de " + m.anio_renta + ".";
  }

  /* ---------- controles ---------- */
  function preparaControles() {
    var sg = $("#sel-grupo");
    sg.innerHTML = '<option value="-1">Todos los avisos</option>' + D.ciudad.grupos.map(function (g) {
      return '<option value="' + g.id + '">' + esc(g.nombre) + "</option>";
    }).join("");
    sg.value = String(E.grupo);
    sg.addEventListener("change", function () { E.grupo = Number(sg.value); escribeHash(); pintaMapa(); pintaRanking(); });
    $("#sel-medida").addEventListener("change", function (e) { E.medida = e.target.value; pintaMapa(); });
    $("#ver-lotes").addEventListener("change", pintaMapa);
    $("#zoom-centro").addEventListener("click", function () {
      E.zoom = !E.zoom;
      this.setAttribute("aria-pressed", String(E.zoom));
      this.textContent = E.zoom ? "Ver toda la ciudad" : "Acercar el centro";
      encuadra();
    });
    $("#ver-hallazgo").addEventListener("click", function () {
      var zv = D.ciudad.grupos.filter(function (g) { return g.nombre.indexOf("Zonas verdes") === 0; })[0];
      if (!zv) return;
      E.grupo = zv.id; E.plazo = 30; E.medida = "dif";
      $("#sel-medida").value = "dif"; $("#ver-lotes").checked = true;
      document.querySelectorAll('input[name="plazo"]').forEach(function (r) { r.checked = Number(r.value) === 30; });
      escribeHash(); pintaTodo();
    });

    var sd = $("#sel-distrito");
    sd.innerHTML += D.distritos.map(function (d) { return '<option value="' + d.c + '">' + esc(d.nombre) + "</option>"; }).join("");
    sd.addEventListener("change", pintaRanking);
    $("#sel-orden").addEventListener("change", pintaRanking);
    $("#ver-todos").addEventListener("click", function () { E.todos = !E.todos; pintaRanking(); });

    document.querySelectorAll('input[name="plazo"]').forEach(function (r) {
      r.checked = Number(r.value) === E.plazo;
      r.addEventListener("change", function () { E.plazo = Number(r.value); escribeHash(); pintaTodo(); });
    });

    var sc = $("#sel-contrato");
    sc.innerHTML = D.ciudad.lotes.map(function (l, i) { return '<option value="' + i + '">' + esc(l.nombre.replace(/ \(.*/, "")) + "</option>"; }).join("");
    sc.value = "1";
    sc.addEventListener("change", pintaLotes);

    $("#ejemplos").addEventListener("click", function (e) {
      var b = e.target.closest("button[data-b]");
      if (b) elige("b", Number(b.getAttribute("data-b")), null, true);
    });
    preparaBuscador();
  }

  /* ---------- buscador ---------- */
  function preparaBuscador() {
    var q = $("#q"), ul = $("#sugerencias"), activos = [], idx = -1;

    function cierra() { ul.hidden = true; q.setAttribute("aria-expanded", "false"); q.removeAttribute("aria-activedescendant"); idx = -1; }
    function marca(i) {
      idx = i;
      Array.prototype.forEach.call(ul.children, function (li, j) { li.setAttribute("aria-selected", j === i ? "true" : "false"); });
      if (i >= 0 && ul.children[i]) { q.setAttribute("aria-activedescendant", ul.children[i].id); ul.children[i].scrollIntoView({ block: "nearest" }); }
    }
    function busca() {
      var t = claveBusca(q.value);
      if (t.length < 2) { cierra(); return; }
      if (/^\d{5}$/.test(t)) {
        activos = [];
        ul.innerHTML = '<li class="nada" role="option" aria-selected="false" aria-disabled="true" id="sug-0">Aquí no se busca por código postal. Escribe el nombre de tu calle o de tu barrio.</li>';
        ul.hidden = false; q.setAttribute("aria-expanded", "true"); idx = -1;
        return;
      }
      var res = [];
      var toks = t.split(" ").filter(function (w) { return !PARTICULAS[w]; });
      if (!toks.length) toks = [t];
      /* todas las palabras escritas deben empezar alguna palabra del nombre, en cualquier orden */
      function casa(palabras) { return toks.every(function (k) { return palabras.some(function (w) { return w.indexOf(k) === 0; }); }); }
      if (t.length >= 3) POPULARES.forEach(function (z) {
        var bb = D.barrios.filter(function (b) { return b.nombre === z[2]; })[0];
        if (bb && (z[0].indexOf(t) === 0 || t.indexOf(z[0]) === 0)) res.push({ tipo: "b", cod: bb.c, nombre: z[1], sub: "Está en el barrio de " + z[2], o: -1 });
      });
      D.barrios.forEach(function (b) { var p = b.k.indexOf(t); if (p > -1) res.push({ tipo: "b", cod: b.c, nombre: b.nombre, sub: "Barrio · " + distPorCod[b.d].nombre, o: p === 0 ? 0 : 2 }); });
      D.distritos.forEach(function (d) { var p = d.k.indexOf(t); if (p > -1) res.push({ tipo: "d", cod: d.c, nombre: d.nombre, sub: "Distrito", o: p === 0 ? 1 : 3 }); });
      res.sort(function (a, b) { return a.o - b.o; });
      res = res.slice(0, 5);
      if (D.calles) {
        var cs = [];
        for (var i = 0; i < D.calles.length && cs.length < 40; i++) {
          var c = D.calles[i];
          var p1 = c.k.indexOf(t);
          if (p1 === 0) cs.push({ c: c, o: 0 }); else if (p1 > -1) cs.push({ c: c, o: 1 }); else if (casa(c.w)) cs.push({ c: c, o: 2 });
        }
        /* si se ha escrito «calle», «paseo», «pza.»…, las vías van antes que los barrios, y primero las de esa clase */
        var clase = CLASES[clave(q.value.replace(/[.,º]/g, " ")).split(" ")[0]] || null, quiereVia = !!clase && clave(q.value).indexOf(" ") > 0;
        if (!quiereVia) clase = null;
        cs.sort(function (a, b) { return (clase ? (a.c.cl === clase ? 0 : 1) - (b.c.cl === clase ? 0 : 1) : 0) || a.o - b.o || b.c.n - a.c.n; });
        var vias = [];
        cs.slice(0, 8 - Math.min(res.length, 3)).forEach(function (x) {
          var b = porCod[x.c.barrios[0][0]];
          vias.push({ tipo: "c", calle: x.c, nombre: x.c.nombre, sub: "Vía · " + (x.c.barrios.length > 1 ? x.c.barrios.length + " barrios" : (b ? b.nombre : "")) });
        });
        res = quiereVia ? vias.concat(res) : res.concat(vias);
      }
      activos = res.slice(0, 9);
      /* si no sale nada, se prueban los nombres que se parecen a lo escrito (erratas: «alcla», «lavapis», «chamberi») */
      if (!activos.length && D.calles && toks.some(function (k) { return tolera(k) > 0; })) activos = buscaParecido(toks);
      if (!activos.length) {
        ul.innerHTML = '<li class="nada" role="option" aria-selected="false" aria-disabled="true" id="sug-0">' + (D.calles ? "No encuentro esa calle. Escribe solo el nombre, sin número (por ejemplo, Alcalá), o tu barrio." : "Buscando calles…") + "</li>";
      } else {
        ul.innerHTML = activos.map(function (r, i) {
          return '<li role="option" id="sug-' + i + '" aria-selected="false"><span>' + esc(r.nombre) + '</span><span class="tipo">' + esc(r.sub) + "</span></li>";
        }).join("");
      }
      ul.hidden = false; q.setAttribute("aria-expanded", "true"); idx = -1;
    }
    /* nombres que se parecen a lo escrito, con una o dos erratas por palabra; primero los más parecidos */
    function buscaParecido(toks) {
      function puntua(palabras) {
        var total = 0;
        for (var i = 0; i < toks.length; i++) {
          var d = parecido(toks[i], palabras);
          if (d > tolera(toks[i])) return -1;
          total += d;
        }
        return total;
      }
      var out = [];
      POPULARES.forEach(function (z) {
        var bb = D.barrios.filter(function (b) { return b.nombre === z[2]; })[0], s = puntua([z[0]]);
        if (bb && s >= 0) out.push({ tipo: "b", cod: bb.c, nombre: z[1], sub: "Está en el barrio de " + z[2], o: s, n: 1e9 });
      });
      D.barrios.forEach(function (b) { var s = puntua(b.k.split(" ")); if (s >= 0) out.push({ tipo: "b", cod: b.c, nombre: b.nombre, sub: "Barrio · " + distPorCod[b.d].nombre, o: s, n: 1e9 }); });
      D.distritos.forEach(function (d) { var s = puntua(d.k.split(" ")); if (s >= 0) out.push({ tipo: "d", cod: d.c, nombre: d.nombre, sub: "Distrito", o: s, n: 1e9 }); });
      D.calles.forEach(function (c) {
        var s = puntua(c.w);
        if (s < 0) return;
        var b = porCod[c.barrios[0][0]];
        out.push({ tipo: "c", calle: c, nombre: c.nombre, sub: "Vía · " + (c.barrios.length > 1 ? c.barrios.length + " barrios" : (b ? b.nombre : "")), o: s, n: c.n });
      });
      out.sort(function (a, b) { return a.o - b.o || b.n - a.n; });
      return out.slice(0, 8);
    }
    function toma(i) {
      var r = activos[i];
      if (!r) return;
      q.value = r.nombre; cierra();
      if (r.tipo === "c") elige("b", r.calle.barrios[0][0], r.calle, true);
      else elige(r.tipo, r.cod, null, true);
    }
    q.addEventListener("focus", function () { cargaCalles().then(function () { if (document.activeElement === q && q.value) busca(); }); });
    q.addEventListener("input", function () { cargaCalles().then(function () { if (document.activeElement === q) busca(); }); busca(); });
    q.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); if (ul.hidden) busca(); if (activos.length) marca((idx + 1) % activos.length); }
      else if (e.key === "ArrowUp") { e.preventDefault(); if (activos.length) marca((idx - 1 + activos.length) % activos.length); }
      else if (e.key === "Enter") { if (!ul.hidden && activos.length) { e.preventDefault(); toma(idx < 0 ? 0 : idx); } }
      else if (e.key === "Escape") cierra();
    });
    ul.addEventListener("mousedown", function (e) { e.preventDefault(); });
    ul.addEventListener("click", function (e) {
      var li = e.target.closest("li[role=option]");
      if (li && !li.classList.contains("nada")) toma(Number(li.id.replace("sug-", "")));
    });
    q.addEventListener("blur", function () { setTimeout(cierra, 120); });
  }

  function elige(tipo, cod, calle, mueve) {
    E.tipo = tipo; E.cod = cod; E.calle = calle || null;
    escribeHash();
    pintaFicha(); marcaMapa(); pintaRanking(); pintaInfoMapa(cod, tipo);
    if (mueve) {
      var s = $("#barrio");
      s.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
      var h = $("#ficha h3"); if (h) { h.setAttribute("tabindex", "-1"); h.focus({ preventScroll: true }); }
    }
  }

  function pintaTodo() { pintaFicha(); pintaMapa(); pintaRanking(); pintaRenta(); pintaLotes(); }

  /* ---------- ficha ---------- */
  function sello(v) {
    if (!v || v.d === null) return "";
    var u = D.ciudad.meta.umbral, claro = v.i !== undefined ? (v.i > 0 || v.s < 0) : true;
    if (claro && v.d >= u) return '<span class="sello mas">Más cierres en plazo de lo normal para sus avisos</span>';
    if (claro && v.d <= -u) return '<span class="sello menos">Menos cierres en plazo de lo normal para sus avisos</span>';
    return '<span class="sello igual">Parecido a lo normal en Madrid</span>';
  }

  function pintaFicha() {
    var b = entidad(), caja = $("#ficha");
    if (!b) { caja.innerHTML = '<p class="vacio">Busca tu calle o tu barrio arriba, o tócalo en el mapa.</p>'; return; }
    var C = D.ciudad, P = E.plazo, v = valores(b, -1, P), cp = P === 7 ? C.ciudad.p7 : C.ciudad.p30;
    var esBarrio = E.tipo === "b";
    var h = '<article class="ficha"><div class="ficha-cab"><div><h3>' + esc(b.nombre) + "</h3>";
    if (esBarrio) h += '<p class="ficha-sub">Barrio del distrito de <button type="button" data-d="' + b.d + '">' + esc(distPorCod[b.d].nombre) + "</button> · " + num(b.pob) + " habitantes</p>";
    else h += '<p class="ficha-sub">Distrito · ' + num(b.pob) + " habitantes</p>";
    h += "</div>" + sello(v) + "</div>";

    if (E.calle && esBarrio) {
      var ca = E.calle;
      h += '<div class="calle-nota"><strong>' + esc(ca.nombre) + "</strong>: " + num(ca.n) + " avisos en 2026";
      if (ca.p7 !== null) h += "; el " + pct(P === 7 ? ca.p7 : ca.p30) + " resueltos en " + P + " días";
      else h += " (pocos para dar cifras de la calle)";
      h += ".";
      if (ca.barrios.length > 1) {
        h += '<div class="chips">Pasa por varios barrios: ' + ca.barrios.map(function (x) {
          var bb = porCod[x[0]];
          return bb ? '<button type="button" class="chip" data-chip="' + x[0] + '" aria-pressed="' + (x[0] === b.c) + '">' + esc(bb.nombre) + "</button>" : "";
        }).join("") + "</div>";
      }
      h += "</div>";
    }

    h += '<div class="tres">';
    h += '<div class="dato"><p class="etq">Con resolución registrada en ' + P + ' días</p><p class="valor">' + pct(v.p) + '</p><p class="comp">Madrid: ' + pct(cp) + " · lo normal para sus avisos: " + pct(v.e) + "</p></div>";
    h += '<div class="dato"><p class="etq">La mitad se resuelve en</p><p class="valor">' + (dias(b.med) || "–") + '</p><p class="comp">Madrid: ' + dias(C.ciudad.mediana) + "</p></div>";
    h += '<div class="dato"><p class="etq">Avisos en 2026</p><p class="valor">' + num(b.n) + '</p><p class="comp">' + num(b.x1000) + " por cada 1.000 vecinos</p></div>";
    h += "</div>";

    var dif = v.d, txt;
    if (Math.abs(dif) < 0.05) txt = "Está justo en lo normal";
    else txt = "Son <strong>" + num(Math.abs(dif), 1) + " puntos " + (dif > 0 ? "más" : "menos") + "</strong>";
    h += '<p class="frase">De cada 100 avisos de ' + esc(b.nombre) + ", " + num(v.p) + " tienen resolución en " + P + " días o menos. Lo normal en Madrid para avisos como los de aquí: " + num(v.e) + " de cada 100. " + txt +
      ' <span class="peq-in">(margen de error del cálculo: de ' + signo(v.i) + " a " + signo(v.s) + "; además, un mismo barrio se mueve unos " + num(C.meta.umbral, 0) + " puntos de un semestre a otro)</span>.</p>";

    /* tabla por tipo de aviso */
    h += '<h4 class="subtitulo">Por tipo de aviso</h4>';
    h += '<p class="clave"><span><i></i>' + esc(b.nombre) + '</span><span><i class="ref"></i>Madrid</span><span>% resueltos en ' + P + " días</span></p>";
    h += '<div class="tabla-caja"><table class="tabla-tipos"><caption class="oculto">Avisos de ' + esc(b.nombre) + ' por tipo, comparados con Madrid</caption><thead><tr><th scope="col">Tipo de aviso</th><th scope="col" class="num">Avisos</th><th scope="col">Resueltos en ' + P + ' días</th><th scope="col" class="num cat-med">La mitad, en</th></tr></thead><tbody>';
    var filas = 0;
    C.grupos.forEach(function (g) {
      var x = valores(b, g.id, P);
      if (!x) return;
      filas++;
      var cg = P === 7 ? g.p7 : g.p30;
      h += '<tr><th scope="row">' + esc(g.nombre) + (g.poco_registro ? ' <span class="marca-reg" title="En toda Madrid, menos de la mitad de estos avisos tiene resolución registrada a los 90 días">pocos cierres a 90 días</span>' : "") + "</th>";
      h += '<td class="num">' + num(x.n) + "</td>";
      h += '<td class="barras"><div class="barra-fila"><div class="barra"><i style="width:' + Math.max(0.5, x.p) + '%"></i></div><span>' + pct(x.p) + "</span></div>" +
        '<div class="barra-fila ref"><div class="barra ref"><i style="width:' + Math.max(0.5, cg) + '%"></i></div><span>' + pct(cg) + "</span></div></td>";
      h += '<td class="num cat-med">' + (dias(x.med) || "sin llegar a la mitad") + '<span class="peq">Madrid: ' + (dias(g.mediana) || "sin llegar") + "</span></td></tr>";
    });
    h += "</tbody></table></div>";
    if (filas < C.grupos.length) h += '<p class="pie">No se muestran los tipos con menos de ' + C.meta.min_grupo + " avisos.</p>";

    /* evolución */
    h += '<h4 class="subtitulo">Evolución</h4><div class="graficos">';
    h += '<figure class="grafico" style="margin:0">' + lineas(b.m, C.ciudad.m, MESES, b.nombre, "Resueltos en 7 días, por mes de 2026") + '<figcaption class="pie">% de avisos resueltos en 7 días según el mes en que se recibieron (2026).</figcaption></figure>';
    h += '<figure class="grafico" style="margin:0">' + lineas(b.a[0], C.ciudad.a[0], C.meta.anios.map(String), b.nombre, "Resueltos en 30 días, por año") + '<figcaption class="pie">% resueltos en 30 días, avisos recibidos de enero a octubre de cada año.</figcaption></figure>';
    h += "</div>";

    /* quién presta el servicio */
    var dc = esBarrio ? b.d : b.c;
    h += '<h4 class="subtitulo">Lotes de los contratos en ' + esc(distPorCod[dc].nombre) + '</h4><ul class="quien">';
    C.lotes.forEach(function (l) {
      var x = l.distritos[dc];
      if (!x) return;
      var lote = l.lotes.filter(function (z) { return z.lote === x[0]; })[0];
      var otros = lote.distritos.filter(function (i) { return i !== dc; }).map(function (i) { return distPorCod[i].nombre; });
      h += '<li><span class="serv">' + esc(l.nombre.replace(/ \(.*/, "")) + '</span><span class="emp">Lote ' + esc(x[0]) + (otros.length ? ", con " + esc(otros.join(", ")) : "") + '</span><span class="res">En este distrito, <span class="' + (x[1] >= 0 ? "pos" : "neg") + '">' + signo(x[1]) + " puntos</span> respecto a lo normal en 30 días</span></li>";
    });
    h += '</ul><p class="pie">Cada servicio municipal se contrata por lotes de varios distritos. Aquí se indica el lote, no se evalúa a nadie: mira «¿De qué depende?».</p>';
    h += "</article>";
    caja.innerHTML = h;

    caja.querySelectorAll("[data-d]").forEach(function (x) { x.addEventListener("click", function () { elige("d", Number(x.getAttribute("data-d")), null, false); }); });
    caja.querySelectorAll("[data-chip]").forEach(function (x) { x.addEventListener("click", function () { elige("b", Number(x.getAttribute("data-chip")), E.calle, false); }); });
  }

  /* gráfico de dos líneas (barrio y Madrid) */
  function lineas(serie, ref, etiquetas, nombre, tit) {
    var W = 480, H = 230, ml = 40, mr = 26, mt = 30, mb = 30, n = etiquetas.length;
    var todos = serie.concat(ref).filter(function (v) { return v !== null && v !== undefined; });
    var lo = Math.max(0, Math.floor((Math.min.apply(null, todos) - 5) / 10) * 10), hi = Math.min(100, Math.ceil((Math.max.apply(null, todos) + 5) / 10) * 10);
    if (hi - lo < 20) { hi = Math.min(100, lo + 20); }
    function X(i) { return ml + (W - ml - mr) * (n === 1 ? 0.5 : i / (n - 1)); }
    function Y(v) { return mt + (H - mt - mb) * (1 - (v - lo) / (hi - lo)); }
    function camino(s) {
      var d = "", abierto = false;
      s.forEach(function (v, i) { if (v === null || v === undefined) { abierto = false; return; } d += (abierto ? "L" : "M") + X(i).toFixed(1) + " " + Y(v).toFixed(1); abierto = true; });
      return d;
    }
    var desc = tit + ". " + nombre + ": " + serie.map(function (v, i) { return etiquetas[i] + " " + (v === null ? "sin dato" : num(v) + " %"); }).join(", ") + ". Madrid: " + ref.map(function (v, i) { return etiquetas[i] + " " + num(v) + " %"; }).join(", ") + ".";
    var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(desc) + '">';
    for (var g = lo; g <= hi; g += (hi - lo) / 2) {
      s += '<line x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(g) + '" y2="' + Y(g) + '" stroke="#d9d5cb" stroke-width="1"/><text x="' + (ml - 6) + '" y="' + (Y(g) + 4) + '" text-anchor="end" font-size="15" fill="#5b6578">' + Math.round(g) + "</text>";
    }
    etiquetas.forEach(function (e, i) {
      if (n > 8 && i % 3 !== 0) return;
      s += '<text x="' + X(i) + '" y="' + (H - 9) + '" text-anchor="middle" font-size="15" fill="#5b6578">' + esc(e) + "</text>";
    });
    s += '<path d="' + camino(ref) + '" fill="none" stroke="#8a93a6" stroke-width="2" stroke-dasharray="5 4"/>';
    s += '<path d="' + camino(serie) + '" fill="none" stroke="#14213d" stroke-width="2.6" stroke-linejoin="round"/>';
    serie.forEach(function (v, i) { if (v !== null && v !== undefined) s += '<circle cx="' + X(i).toFixed(1) + '" cy="' + Y(v).toFixed(1) + '" r="3" fill="#14213d"/>'; });
    s += '<g font-size="15"><line x1="' + ml + '" x2="' + (ml + 22) + '" y1="12" y2="12" stroke="#14213d" stroke-width="2.6"/><text x="' + (ml + 27) + '" y="17" fill="#14213d">' + esc(nombre.length > 26 ? nombre.slice(0, 25) + "…" : nombre) + "</text>" +
      '<line x1="' + (W - 92) + '" x2="' + (W - 70) + '" y1="12" y2="12" stroke="#8a93a6" stroke-width="2" stroke-dasharray="5 4"/><text x="' + (W - 65) + '" y="17" fill="#5b6578">Madrid</text></g>';
    return s + "</svg>";
  }

  /* ---------- mapa ---------- */
  function contratoDeGrupo() {
    if (E.grupo < 0) return null;
    var nombre = D.ciudad.grupos[E.grupo].nombre;
    return D.ciudad.lotes.filter(function (l) { return l.grupos.indexOf(nombre) > -1; })[0] || null;
  }

  function pintaMapa() {
    var M = D.mapa, P = E.plazo, vals = {}, min = Infinity, max = -Infinity;
    D.barrios.forEach(function (b) {
      var v = valores(b, E.grupo, P);
      vals[b.c] = v;
      if (v && v.p !== null) { min = Math.min(min, v.p); max = Math.max(max, v.p); }
    });
    var gnom = E.grupo < 0 ? "todos los avisos" : D.ciudad.grupos[E.grupo].nombre.toLowerCase();
    var s = '<svg viewBox="-6 -6 ' + (M.ancho + 12) + " " + (M.alto + 12) + '" role="img" aria-label="Mapa de los barrios de Madrid coloreado según ' + (E.medida === "dif" ? "la diferencia con lo normal" : "el porcentaje resuelto") + " en " + P + " días, " + esc(gnom) + '. Los mismos datos están en la tabla del ranking."><defs><pattern id="sin-dato" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#ecebe6"/><line x1="0" y1="0" x2="0" y2="6" stroke="#8a93a6" stroke-width="2"/></pattern></defs><g>';
    D.barrios.forEach(function (b) {
      var v = vals[b.c], f = (!v || v.p === null) ? "url(#sin-dato)" : E.medida === "dif" ? color(v.d) : colorSec(v.p, min, max);
      s += '<path class="b' + (E.tipo === "b" && E.cod === b.c ? " sel" : "") + '" data-c="' + b.c + '" d="' + M.barrios[b.c] + '" fill="' + f + '"><title>' + esc(b.nombre) + (v ? ": " + pct(v.p) + " en " + P + " días (" + signo(v.d) + " sobre lo normal)" : ": pocos avisos") + "</title></path>";
    });
    s += "</g>";
    var con = contratoDeGrupo(), lotes = $("#ver-lotes").checked && con;
    M.bordes.forEach(function (x) {
      var esLote = lotes && con.distritos[x[0]] && con.distritos[x[1]] && con.distritos[x[0]][0] !== con.distritos[x[1]][0];
      s += '<path class="' + (esLote ? "lim-l" : "lim-d") + '" d="' + x[2] + '"/>';
    });
    s += "</svg>";
    $("#mapa-svg").innerHTML = s;
    var sel = $("#mapa-svg path.sel"); if (sel) sel.parentNode.appendChild(sel);
    rotula();
    encuadra();

    var svg = $("#mapa-svg svg");
    svg.addEventListener("click", function (e) { var p = e.target.closest("path.b"); if (p) elige("b", Number(p.getAttribute("data-c")), null, false); });
    svg.addEventListener("mouseover", function (e) { var p = e.target.closest("path.b"); if (p) pintaInfoMapa(Number(p.getAttribute("data-c")), "b"); });

    var ley = "";
    if (E.medida === "dif") {
      ley = "<span>Menos de lo normal</span><span class=\"escala\" aria-hidden=\"true\">" + ESCALA.map(function (c) { return '<i style="background:' + c + '"></i>'; }).join("") + "</span><span>Más</span><span>(cortes: ±2, ±5, ±10 y ±15 puntos)</span>";
    } else {
      ley = "<span>" + pct(min) + '</span><span class="escala" aria-hidden="true">' + SECUENCIAL.map(function (c) { return '<i style="background:' + c + '"></i>'; }).join("") + "</span><span>" + pct(max) + "</span>";
    }
    ley += '<span class="sin"><i></i>Menos de ' + D.ciudad.meta.min_grupo + " avisos</span>";
    $("#leyenda").innerHTML = ley;
    $("#mapa-pie").textContent = "Avisos de 2026 (" + gnom + "), resueltos en " + P + " días. " + (con ? (lotes ? "La línea gruesa separa los lotes del contrato de " + con.nombre.replace(/ \(.*/, "").toLowerCase() + "." + (con.hasta ? " Ese reparto estuvo en vigor hasta el " + fecha(con.hasta) + "; el mapa cuenta también los avisos posteriores, y la tabla de lotes solo los anteriores." : "") : "") : (E.grupo < 0 ? "Elige un tipo de aviso para ver los límites de los lotes de su contrato." : ""));
    $("#sel-grupo").value = String(E.grupo);
    $("#ver-lotes").disabled = !con;

    var ml = "";
    if (con) {
      ml = '<div class="caja"><h3>' + esc(con.nombre.replace(/ \(.*/, "")) + '</h3><p class="mini">' + con.lotes.length + " lotes. Diferencia con lo normal en 30 días:</p><table><thead><tr><th scope=\"col\">Lote</th><th scope=\"col\">Distritos</th><th scope=\"col\" class=\"num\">Dif.</th></tr></thead><tbody>" +
        con.lotes.map(function (l) { return "<tr><td>" + esc(l.lote) + "</td><td>" + esc(l.distritos.map(function (i) { return distPorCod[i].nombre; }).join(", ")) + '</td><td class="num ' + (l.dif >= 0 ? "pos" : "neg") + '">' + signo(l.dif) + "</td></tr>"; }).join("") + "</tbody></table></div>";
    }
    $("#mapa-lotes").innerHTML = ml;
    pintaInfoMapa(E.cod, E.tipo);
  }
  /* acerca el mapa a los siete distritos del centro (dentro de la M-30), donde los barrios son más pequeños */
  function encuadra() {
    var svg = $("#mapa-svg svg"), M = D.mapa;
    if (!svg) return;
    svg.classList.toggle("cerca", E.zoom);
    /* los rótulos se dibujan siempre a unos 11 px de pantalla, sea cual sea el encuadre */
    function letra() {
      var vb = svg.getAttribute("viewBox").split(" "), k = Number(vb[2]) / (svg.clientWidth || 600), g = svg.querySelector(".rotulos");
      if (g) { g.style.fontSize = (11 * k).toFixed(2) + "px"; g.style.strokeWidth = (3 * k).toFixed(2) + "px"; }
    }
    if (!E.zoom) { svg.setAttribute("viewBox", "-6 -6 " + (M.ancho + 12) + " " + (M.alto + 12)); letra(); return; }
    var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    svg.querySelectorAll("path.b").forEach(function (p) {
      if (Math.floor(Number(p.getAttribute("data-c")) / 100) > 7) return;
      var b = p.getBBox();
      x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y); x1 = Math.max(x1, b.x + b.width); y1 = Math.max(y1, b.y + b.height);
    });
    if (x1 > x0) svg.setAttribute("viewBox", [x0 - 8, y0 - 8, x1 - x0 + 16, y1 - y0 + 16].map(function (v) { return v.toFixed(1); }).join(" "));
    letra();
  }
  /* nombre de cada distrito, en el centro de sus barrios */
  function rotula() {
    var svg = $("#mapa-svg svg"), cajas = {};
    svg.querySelectorAll("path.b").forEach(function (p) {
      var d = Math.floor(Number(p.getAttribute("data-c")) / 100), b = p.getBBox(), c = cajas[d] || (cajas[d] = [Infinity, Infinity, -Infinity, -Infinity]);
      c[0] = Math.min(c[0], b.x); c[1] = Math.min(c[1], b.y); c[2] = Math.max(c[2], b.x + b.width); c[3] = Math.max(c[3], b.y + b.height);
    });
    var g = '<g class="rotulos" aria-hidden="true">';
    Object.keys(cajas).forEach(function (d) {
      var c = cajas[d], n = distPorCod[d].nombre.replace("Fuencarral-El Pardo", "Fuencarral").replace("Moncloa-Aravaca", "Moncloa").replace("San Blas-Canillejas", "San Blas").replace("Puente de Vallecas", "Pte. Vallecas").replace("Villa de Vallecas", "V. Vallecas");
      g += '<text class="' + (Number(d) <= 7 ? "dentro" : "fuera") + '" x="' + ((c[0] + c[2]) / 2).toFixed(1) + '" y="' + ((c[1] + c[3]) / 2).toFixed(1) + '" text-anchor="middle">' + esc(n) + "</text>";
    });
    svg.insertAdjacentHTML("beforeend", g + "</g>");
  }
  function marcaMapa() {
    var a = $("#mapa-svg path.sel"); if (a) a.classList.remove("sel");
    if (E.tipo === "b") { var p = $('#mapa-svg path.b[data-c="' + E.cod + '"]'); if (p) { p.classList.add("sel"); p.parentNode.appendChild(p); } }
  }
  function pintaInfoMapa(cod, tipo) {
    var b = tipo === "b" ? porCod[cod] : null, caja = $("#mapa-info");
    if (!b) { caja.innerHTML = '<p class="vacio">Pasa el cursor o toca un barrio para ver sus cifras. La tabla de abajo recoge los mismos datos.</p>'; return; }
    var v = valores(b, E.grupo, E.plazo), g = E.grupo < 0 ? "Todos los avisos" : D.ciudad.grupos[E.grupo].nombre;
    var h = '<div class="caja"><h3>' + esc(b.nombre) + '</h3><p class="mini">' + esc(distPorCod[b.d].nombre) + " · " + esc(g) + "</p>";
    if (!v) h += '<p class="mini">Menos de ' + D.ciudad.meta.min_grupo + " avisos de este tipo: no se dan cifras.</p>";
    else h += '<p class="mini"><strong>' + pct(v.p) + "</strong> resueltos en " + E.plazo + " días (" + num(v.n) + " avisos). Lo normal: " + pct(v.e) + '. Diferencia: <span class="' + (v.d >= 0 ? "pos" : "neg") + '">' + signo(v.d) + " puntos</span>.</p>";
    h += '<button type="button" class="boton" id="ir-ficha">Ver la ficha completa</button></div>';
    caja.innerHTML = h;
    $("#ir-ficha").addEventListener("click", function () { elige("b", b.c, null, true); });
  }

  /* ---------- ranking ---------- */
  function difSvg(v, rango) {
    var W = 120, H = 18, R = rango || 20, x0 = W / 2;
    function X(d) { return x0 + Math.max(-R, Math.min(R, d)) / R * (W / 2 - 3); }
    var s = '<svg viewBox="0 0 ' + W + " " + H + '" aria-hidden="true" preserveAspectRatio="none"><line x1="' + x0 + '" x2="' + x0 + '" y1="1" y2="' + (H - 1) + '" stroke="#5b6578" stroke-width="1"/>';
    var a = Math.min(x0, X(v.d)), w = Math.abs(X(v.d) - x0);
    s += '<rect x="' + a.toFixed(1) + '" y="5" width="' + Math.max(1, w).toFixed(1) + '" height="8" fill="' + (v.d >= 0 ? "#1f5fa8" : "#b4530a") + '"/>';
    if (v.i !== undefined && v.i !== null) s += '<line x1="' + X(v.i).toFixed(1) + '" x2="' + X(v.s).toFixed(1) + '" y1="9" y2="9" stroke="#14213d" stroke-width="1.6"/>';
    return s + "</svg>";
  }
  function pintaRanking() {
    var P = E.plazo, dsel = Number($("#sel-distrito").value), orden = $("#sel-orden").value;
    var filas = D.barrios.map(function (b) { return { b: b, v: valores(b, E.grupo, P) }; }).filter(function (x) { return x.v && x.v.p !== null; });
    filas.sort(function (a, b) { return b.v.d - a.v.d; });
    filas.forEach(function (x, i) { x.pos = i + 1; });
    var total = filas.length;
    if (dsel) filas = filas.filter(function (x) { return x.b.d === dsel; });
    if (orden === "pct") filas.sort(function (a, b) { return b.v.p - a.v.p; });
    else if (orden === "n") filas.sort(function (a, b) { return b.v.n - a.v.n; });
    else if (orden === "nombre") filas.sort(function (a, b) { return a.b.nombre.localeCompare(b.b.nombre, "es"); });
    var verTodos = E.todos || dsel;
    var mostrar = filas;
    if (!verTodos && filas.length > 20) {
      var act = E.tipo === "b" ? filas.filter(function (x) { return x.b.c === E.cod; })[0] : null;
      if (orden === "nombre") {
        mostrar = filas.slice(0, 15);
        if (act && mostrar.indexOf(act) < 0) mostrar = mostrar.concat([act]);
      } else {
        mostrar = filas.slice(0, 10).concat(filas.slice(-10));
        if (act && mostrar.indexOf(act) < 0) { mostrar = filas.slice(0, 10).concat([act], filas.slice(-10)); }
      }
    }
    var h = "";
    mostrar.forEach(function (x, i) {
      if (!verTodos && filas.length > 20 && i > 0 && filas.indexOf(x) - filas.indexOf(mostrar[i - 1]) > 1) h += '<tr class="corte"><td colspan="6" class="pie">…</td></tr>';
      var es = E.tipo === "b" && E.cod === x.b.c;
      h += "<tr" + (es ? ' class="actual"' : "") + '><td class="num">' + x.pos + '</td><td class="nombre"><button type="button" data-b="' + x.b.c + '">' + esc(x.b.nombre) + '</button><span class="peq">' + esc(distPorCod[x.b.d].nombre) + "</span></td>" +
        '<td class="num col-n">' + num(x.v.n) + '</td><td class="num">' + pct(x.v.p) + '</td><td class="num col-esp">' + pct(x.v.e) + '</td><td><div class="difbar"><span class="num ' + (x.v.d >= 0 ? "pos" : "neg") + '">' + signo(x.v.d) + "</span>" + difSvg(x.v) + "</div></td></tr>";
    });
    $("#tabla-ranking tbody").innerHTML = h;
    $("#tabla-ranking tbody").querySelectorAll("button[data-b]").forEach(function (x) { x.addEventListener("click", function () { elige("b", Number(x.getAttribute("data-b")), null, true); }); });
    var g = E.grupo < 0 ? "todos los avisos" : D.ciudad.grupos[E.grupo].nombre.toLowerCase();
    $("#ranking-nota").textContent = "N.º es la posición entre los " + total + " barrios con datos según la diferencia entre el porcentaje resuelto en " + P + " días y lo normal para su mezcla de avisos (" + g + "). " + (E.grupo < 0 ? "La raya fina es el margen de error." : "El tipo de aviso se cambia en el mapa.");
    var bt = $("#ver-todos");
    bt.hidden = !!(dsel || filas.length <= 20);
    bt.textContent = E.todos ? "Ver menos barrios" : "Ver los " + filas.length + " barrios";
  }

  /* ---------- ¿de qué depende? ---------- */
  function pintaRenta() {
    var R = D.ciudad.renta, P = E.plazo, k = P === 7 ? "dif7" : "dif30", rho = P === 7 ? R.rho7 : R.rho30;
    $("#renta-texto").innerHTML = "Agrupando los 131 barrios en cuatro tramos de renta, la diferencia con lo normal en " + P + " días apenas cambia: va de " +
      signo(Math.min.apply(null, R.cuartiles.map(function (c) { return c[k]; }))) + " a " + signo(Math.max.apply(null, R.cuartiles.map(function (c) { return c[k]; }))) +
      " puntos, sin orden entre tramos. No se aprecia relación entre la renta del barrio y la diferencia (ρ de Spearman = " + num(rho.rho, 2) + "; con 131 barrios, un valor así no se distingue de cero). Lo que sí cambia es cuánto se avisa: " +
      num(R.cuartiles[0].x1000) + " avisos por 1.000 vecinos en el tramo de renta más baja; " + num(R.cuartiles[1].x1000) + ", " + num(R.cuartiles[2].x1000) + " y " + num(R.cuartiles[3].x1000) + " en los tres siguientes.";
    var h = '<table><caption class="oculto">Diferencia con lo normal por tramo de renta</caption><thead><tr><th scope="col">Tramo de renta por persona</th><th scope="col" class="num">Resueltos</th><th scope="col">Diferencia</th></tr></thead><tbody>';
    R.cuartiles.forEach(function (c, i) {
      h += '<tr><th scope="row">' + ["Más baja", "Media-baja", "Media-alta", "Más alta"][i] + '<span class="peq">media: ' + num(c.renta) + " €</span></th><td class=\"num\">" + pct(P === 7 ? c.p7 : c.p30) + '</td><td><div class="difbar"><span class="num ' + (c[k] >= 0 ? "pos" : "neg") + '">' + signo(c[k]) + "</span>" + difSvg({ d: c[k] }, 5) + "</div></td></tr>";
    });
    $("#renta-grafico").innerHTML = h + "</tbody></table><p class=\"fuente\">Renta media disponible por persona (" + D.ciudad.meta.anio_renta + "), Panel de indicadores de distritos y barrios.</p>";
  }

  function pintaLotes() {
    var l = D.ciudad.lotes[Number($("#sel-contrato").value)];
    var nd = function (ids) { return ids.map(function (i) { return distPorCod[i].nombre; }).join(", "); };
    var h = '<div class="tabla-caja"><table><caption class="oculto">Lotes del contrato de ' + esc(l.nombre) + '</caption><thead><tr><th scope="col">Lote y distritos</th><th scope="col" class="num">En 30 días</th><th scope="col">Diferencia</th></tr></thead><tbody>';
    l.lotes.forEach(function (x) {
      h += '<tr><th scope="row">Lote ' + esc(x.lote) + '<span class="peq">' + esc(nd(x.distritos)) + '</span></th><td class="num">' + pct(x.pct) + '<span class="peq">lo normal: ' + pct(x.esp) + '</span></td><td><div class="difbar"><span class="num ' + (x.dif >= 0 ? "pos" : "neg") + '">' + signo(x.dif) + "</span>" + difSvg({ d: x.dif }) + "</div></td></tr>";
    });
    h += "</tbody></table></div>";
    h += '<p style="margin-top:.8rem">';
    if (l.fd) {
      h += "Entre distritos que se tocan, la diferencia media entre sus barrios vecinos es de <strong>" + num(l.fd.distinto, 1) + " puntos</strong> cuando los separa un límite de lote (" + l.fd.pares_distinto + " pares de distritos) y de <strong>" + num(l.fd.mismo, 1) + "</strong> cuando están en el mismo lote (" + l.fd.pares_mismo + " pares). ";
      if (l.fd.p < 0.001) h += "Una diferencia así sería muy rara por azar (p &lt; 0,001).";
      else if (l.fd.p < 0.02) h += "Es un salto moderado, difícil de atribuir al azar (p = " + num(l.fd.p, 3) + ").";
      else if (l.fd.p < 0.05) h += "La señal es débil (p = " + num(l.fd.p, 3) + ") y depende de un solo lote.";
      else h += "No hay diferencia: en este servicio el lote no se nota (p = " + num(l.fd.p, 2) + ").";
    } else {
      h += "Aquí no se comparan fronteras, porque dos distritos están repartidos entre dos lotes. En la tabla, los tres lotes quedan a menos de 2 puntos de lo normal.";
    }
    h += "</p>";
    h += '<p class="fuente">' + esc(l.vigencia) + ' <a href="' + esc(l.fuente.replace(/^.*?(https?:)/, "$1")) + '">' + esc(l.fuente.replace(/:\s*https?:.*$/, "")) + "</a></p>";
    $("#lotes-tabla").innerHTML = h;
  }
})();
