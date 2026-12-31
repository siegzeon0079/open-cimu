  // Inline schematic canvas parity: crop the duplicate 44px SVG header band
  // (the .sheet-head strip already shows title + Sheet N/M + size pills) and
  // remember the original geometry on data-* attributes for export restore.
  function cropInlineSchematic(svgEl) {
    if (!svgEl || !svgEl.classList.contains("cimu-sheet-svg")) return;
    var vb = svgEl.getAttribute("viewBox") || "";
    var parts = vb.split(/[\s,]+/).map(Number);
    if (parts.length !== 4 || parts[2] <= 0 || parts[3] <= 44) return;
    var h = parseFloat(svgEl.getAttribute("height")) || parts[3];
    svgEl.setAttribute("data-orig-viewbox", vb);
    svgEl.setAttribute("data-orig-height", String(h));
    var hdr = svgEl.querySelector(".svg-hdr");
    if (hdr) hdr.style.display = "none";
    svgEl.setAttribute("viewBox", "0 44 " + parts[2] + " " + (parts[3] - 44));
    svgEl.setAttribute("height", String(h - 44));
  }
  document.querySelectorAll(".sheet-body svg.cimu-sheet-svg").forEach(cropInlineSchematic);

  // Fit | 100% zoom toggle per schematic card
  function setSheetZoom(card, mode) {
    var body = card ? card.querySelector(".sheet-body") : null;
    if (body) body.classList.toggle("zoom-100", mode === "100");
    var fitBtn = card ? card.querySelector("[data-zoom-fit]") : null;
    var fullBtn = card ? card.querySelector("[data-zoom-100]") : null;
    if (fitBtn) fitBtn.classList.toggle("active", mode !== "100");
    if (fullBtn) fullBtn.classList.toggle("active", mode === "100");
  }
  document.querySelectorAll("[data-zoom-fit]").forEach(function (btn) {
    btn.addEventListener("click", function () { setSheetZoom(btn.closest(".sheet-card"), "fit"); });
  });
  document.querySelectorAll("[data-zoom-100]").forEach(function (btn) {
    btn.addEventListener("click", function () { setSheetZoom(btn.closest(".sheet-card"), "100"); });
  });

  document.querySelectorAll("[data-copy-sheet]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var card = btn.closest(".sheet-card");
      copySvgAsPng(card ? card.querySelector("svg") : null, btn);
    });
  });
  document.querySelectorAll("[data-save-sheet]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var idx = Number(btn.dataset.saveSheet);
      var card = btn.closest(".sheet-card");
      var svgEl = card ? card.querySelector("svg") : null;
      saveSvgAsPng(svgEl, "sheet" + (idx + 1) + "_schematic.png", btn);
    });
  });
  document.querySelectorAll("[data-dl-sheet]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var idx = Number(btn.dataset.dlSheet);
      var card = btn.closest(".sheet-card");
      var svgEl = card ? card.querySelector("svg") : null;
      downloadSvg(svgEl, "sheet" + (idx + 1) + "_schematic.svg");
    });
  });

  // Future simulator panels can mount beside these dossier panels; simulator
  // runtime remains separate while C3.3 is HELD.
  // Tabs
  var tabbar = document.getElementById("tabbar");
  var schematicsWrap = document.getElementById("schematics-wrap");
  tabbar.addEventListener("click", function (ev) {
    var btn = ev.target.closest(".tab-btn");
    if (!btn) return;
    document.querySelectorAll(".tab-btn").forEach(function (b) { b.classList.remove("active"); });
    btn.classList.add("active");
    activeTab = btn.dataset.tab;
    document.querySelectorAll(".tab-panel").forEach(function (p) {
      p.classList.remove("active");
    });
    var panel = document.getElementById("panel-" + activeTab);
    if (panel) panel.classList.add("active");
    schematicsWrap.style.display = activeTab === "schematics" ? "" : "none";
  });

  // Classic | Compact layout shell (pure DOM construction)
  var compactShell = document.getElementById("compact-shell");
  var compactRail = el("nav", "compact-rail");
  compactRail.setAttribute("aria-label", "Compact navigation");
  var compactTitle = el("div", "compact-title", payload.source);
  var compactSub = el("div", "compact-sub");
  compactRail.appendChild(compactTitle);
  compactRail.appendChild(compactSub);
  var compactNav = el("div", "compact-nav");
  [
    ["compact-overview", "Overview", "Resumen"],
    ["compact-schematics", "Schematics", "Esquemas"],
    ["compact-components", "Components (BOM)", "Componentes (BOM)"],
    ["compact-netlist", "Netlist / Wires", "Netlist / Cables"],
    ["compact-plcio", "PLC I/O", "E/S del PLC"],
    ["compact-lint", "Lint", "Diagnostico"],
    ["compact-export", "Export", "Exportar"]
  ].forEach(function (a) {
    var link = el("a", "compact-link", a[1]);
    link.href = "#" + a[0];
    link.dataset.en = a[1];
    link.dataset.es = a[2];
    compactNav.appendChild(link);
  });
  compactRail.appendChild(compactNav);
  var compactMain = el("div", "compact-main");
  var compactSections = {};
  function addCompactSection(id, en, es) {
    var sec = el("section", "compact-section");
    sec.id = id;
    var head = el("h2", "compact-sec-head", en);
    head.dataset.en = en;
    head.dataset.es = es;
    sec.appendChild(head);
    var body = el("div", "compact-sec-body");
    sec.appendChild(body);
    compactMain.appendChild(sec);
    compactSections[id] = body;
  }
  addCompactSection("compact-overview", "Overview", "Resumen");
  var kpiGrid = el("div", "kpi-grid");
  kpiMap.forEach(function (k) {
    var card = el("div", "kpi-card");
    var lbl = el("span", "kpi-card-lbl", k[1]);
    lbl.dataset.en = k[1];
    lbl.dataset.es = k[2];
    card.appendChild(lbl);
    var val = el("span", "kpi-card-val", 0);
    val.dataset.kpi = k[0];
    card.appendChild(val);
    kpiGrid.appendChild(card);
  });
  compactSections["compact-overview"].appendChild(kpiGrid);
  addCompactSection("compact-schematics", "Schematics", "Esquemas");
  addCompactSection("compact-components", "Components (BOM)", "Componentes (BOM)");
  addCompactSection("compact-netlist", "Netlist / Wires", "Netlist / Cables");
  addCompactSection("compact-plcio", "PLC I/O", "E/S del PLC");
  addCompactSection("compact-lint", "Lint", "Diagnostico");
  addCompactSection("compact-export", "Export", "Exportar");
  compactShell.appendChild(compactRail);
  compactShell.appendChild(compactMain);
  function updateCompactHead() {
    compactTitle.textContent = payload.source;
    var count = payload.sheets.length;
    if (lang === "es") {
      compactSub.textContent = "Dossier ISA-101 \u00b7 CADe_SIMU \u00b7 "
        + count + (count === 1 ? " hoja" : " hojas");
    } else {
      compactSub.textContent = "ISA-101 Dossier \u00b7 CADe_SIMU \u00b7 "
        + count + (count === 1 ? " sheet" : " sheets");
    }
  }
  function updateCompactKpis() {
    var valueFor = kpiValueFactory(sheet());
    kpiGrid.querySelectorAll("[data-kpi]").forEach(function (node) {
      node.textContent = valueFor(node.dataset.kpi);
    });
  }
  function updateCompactSections() {
    ["components", "netlist", "plcio", "lint", "export"].forEach(function (tid) {
      compactSections["compact-" + tid].replaceChildren(renderers[tid]());
    });
  }
  function setLayout(layout) {
    var normalized = layout === "compact" ? "compact" : "classic";
    document.documentElement.dataset.layout = normalized;
    try { localStorage.setItem("cimu-layout", normalized); } catch (e) { /* private mode */ }
    if (normalized === "compact") {
      compactSections["compact-schematics"].appendChild(schematicsWrap);
      schematicsWrap.style.display = "";
    } else {
      var main = document.querySelector("body > main");
      if (main) main.insertBefore(schematicsWrap, main.firstChild);
      schematicsWrap.style.display = activeTab === "schematics" ? "" : "none";
    }
    updateCompactKpis();
    updateCompactSections();
  }

  // Theme toggle
  var root = document.documentElement;
  function setTheme(theme) {
    var normalized = theme === "dark" ? "dark" : "light";
    root.dataset.theme = normalized;
    try { localStorage.setItem("cimu-theme", normalized); } catch (e) { /* private mode */ }
  }
  var saved = null;
  try { saved = localStorage.getItem("cimu-theme"); } catch (e) { /* private mode */ }
  setTheme(saved === "dark" ? "dark" : "light");
  document.getElementById("theme-toggle").addEventListener("click", function () {
    setTheme(root.dataset.theme === "dark" ? "light" : "dark");
  });

  // Language toggle (EN/ES) with lint + sheet selector localization
  function localizeLintMessages() {
    document.querySelectorAll("[data-lint-code]").forEach(function (td) {
      var code = td.dataset.lintCode;
      var message = td.dataset.lintMessage;
      var detail = td.dataset.lintDetail || "";
      td.textContent = lang === "es" ? localize(code, message, detail) : message;
    });
  }
  function setLang(newLang) {
    lang = newLang === "es" ? "es" : "en";
    document.querySelectorAll("[data-en]").forEach(function (node) {
      if (node.dataset.en) node.textContent = lang === "es" ? node.dataset.es : node.dataset.en;
    });
    document.querySelectorAll("[data-ph-en]").forEach(function (node) {
      node.placeholder = lang === "es" ? node.dataset.phEs : node.dataset.phEn;
    });
    document.documentElement.lang = lang;
    document.getElementById("lang-en").classList.toggle("active", lang === "en");
    document.getElementById("lang-es").classList.toggle("active", lang === "es");
    buildSheetOptions();
    updateSubtitle();
    updateCompactHead();
    updateTabLabels();
    localizeLintMessages();
    try { localStorage.setItem("cimu-lang", lang); } catch (e) { /* private mode */ }
  }
  var savedLang = null;
  try { savedLang = localStorage.getItem("cimu-lang"); } catch (e) { /* private mode */ }
  setLang(savedLang === "es" ? "es" : "en");
  document.getElementById("lang-en").addEventListener("click", function () { setLang("en"); });
  document.getElementById("lang-es").addEventListener("click", function () { setLang("es"); });

  var savedLayout = null;
  try { savedLayout = localStorage.getItem("cimu-layout"); } catch (e) { /* private mode */ }
  setLayout(savedLayout === "compact" ? "compact" : "classic");

  // Sync theme/language/export from outer GitHub Pages shell
  window.addEventListener("message", function (ev) {
    var msg = ev && ev.data;
    if (!msg || typeof msg !== "object") return;
    if (msg.type === "open-cimu-theme" && (msg.theme === "light" || msg.theme === "dark")) {
      setTheme(msg.theme);
    } else if (msg.type === "open-cimu-lang" && (msg.lang === "en" || msg.lang === "es")) {
      setLang(msg.lang);
    } else if (msg.type === "open-cimu-layout"
        && (msg.layout === "classic" || msg.layout === "compact")) {
      setLayout(msg.layout);
    } else if (msg.type === "open-cimu-export" && typeof msg.format === "string") {
      exportFormat(msg.format);
    }
  });

  // init: selector hidden for single-sheet projects
  sheetSelect.hidden = !multiSheet;
  buildSheetOptions();
  switchSheet(0);
})();
