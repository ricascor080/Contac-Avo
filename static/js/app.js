// AvoControl ERP — comportamiento mínimo de la interfaz (sin dependencias)
(function () {
  var root = document.documentElement;
  var KEY = "avocontrol.sidebar";

  function guardar(v) { try { localStorage.setItem(KEY, v); } catch (e) {} }

  document.addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-toggle-sidebar]");
    if (btn) {
      if (window.matchMedia("(max-width: 900px)").matches) {
        root.classList.toggle("sidebar-open");
      } else {
        var col = root.classList.toggle("sidebar-collapsed");
        guardar(col ? "collapsed" : "open");
      }
      return;
    }
    // En celular: la X, el fondo oscuro o elegir una opción cierran el menú
    if (ev.target.closest("[data-close-sidebar]") || (root.classList.contains("sidebar-open") && ev.target.closest(".sidebar .nav a"))) {
      root.classList.remove("sidebar-open");
      return;
    }

    // Cierra el menú de usuario al hacer clic fuera de él
    document.querySelectorAll("details.user-menu[open]").forEach(function (d) {
      if (!d.contains(ev.target)) d.removeAttribute("open");
    });

    var reveal = ev.target.closest("[data-reveal]");
    if (reveal) {
      var input = document.getElementById(reveal.getAttribute("data-reveal"));
      var visible = input.type === "text";
      input.type = visible ? "password" : "text";
      reveal.setAttribute("aria-label", visible ? "Mostrar contraseña" : "Ocultar contraseña");
    }
  });

  // Secciones del menú lateral plegables (se recuerda por navegador; la sección activa siempre abierta)
  var SEC = "avocontrol.menu";
  function leerSecciones() { try { return JSON.parse(localStorage.getItem(SEC) || "{}"); } catch (e) { return {}; } }
  function aplicarSecciones() {
    var estado = leerSecciones();
    document.querySelectorAll(".nav-section[data-sec]").forEach(function (sec) {
      var clave = sec.getAttribute("data-sec");
      if (sec.hasAttribute("data-activa") || !(clave in estado)) return;
      var cerrada = estado[clave] === "cerrada";
      sec.classList.toggle("closed", cerrada);
      var b = sec.querySelector("[data-toggle-sec]");
      if (b) b.setAttribute("aria-expanded", cerrada ? "false" : "true");
    });
  }
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-toggle-sec]");
    if (!b) return;
    var sec = b.closest(".nav-section");
    var cerrada = sec.classList.toggle("closed");
    b.setAttribute("aria-expanded", cerrada ? "false" : "true");
    var estado = leerSecciones();
    estado[sec.getAttribute("data-sec")] = cerrada ? "cerrada" : "abierta";
    try { localStorage.setItem(SEC, JSON.stringify(estado)); } catch (e) {}
  });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", aplicarSecciones);
  else aplicarSecciones();

  // Tecla Esc cierra el menú de usuario
  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") document.querySelectorAll("details.user-menu[open]").forEach(function (d) { d.removeAttribute("open"); });
  });

  // Tablas responsivas: en celular cada fila se muestra como tarjeta.
  // Copia el título de cada columna a sus celdas (data-label) para que el CSS lo muestre.
  function etiquetarTablas() {
    document.querySelectorAll("table.table:not(.no-rt)").forEach(function (t) {
      if (!t.tHead || !t.tHead.rows.length) return;
      var titulos = Array.prototype.map.call(t.tHead.rows[0].cells, function (th) { return th.textContent.trim(); });
      var filas = [];
      Array.prototype.forEach.call(t.tBodies, function (b) { filas = filas.concat(Array.prototype.slice.call(b.rows)); });
      if (t.tFoot) filas = filas.concat(Array.prototype.slice.call(t.tFoot.rows));
      filas.forEach(function (tr) {
        var col = 0;
        Array.prototype.forEach.call(tr.cells, function (td) {
          if (!td.hasAttribute("data-label")) td.setAttribute("data-label", td.colSpan > 1 ? "" : (titulos[col] || ""));
          if (td.colSpan >= titulos.length) td.classList.add("rt-full");
          col += td.colSpan || 1;
        });
      });
      t.classList.add("rt");
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", etiquetarTablas);
  else etiquetarTablas();

  // Evita doble envío de formularios (doble clic en "Guardar")
  document.addEventListener("submit", function (ev) {
    var b = ev.target.querySelector("button[type=submit]");
    if (b) { setTimeout(function () { b.disabled = true; }, 0); }
  });
})();
