(function () {
  "use strict";
  var ES_MESSAGES = __ES_MESSAGES__;
  var payload = JSON.parse(document.getElementById("cimu-data").textContent);
  var multiSheet = payload.sheets.length > 1;
  var activeIdx = 0;
  var lang = "en";
  var activeTab = "schematics";
  var logicMode = "lad";
  var isEmbedded = false;
  try {
    isEmbedded = window.self !== window.top;
  } catch (e) {
    isEmbedded = true;
  }
  if (isEmbedded || (location.search && location.search.includes("embed=1"))) {
    document.documentElement.classList.add("embedded");
  }

  function sheet() { return payload.sheets[activeIdx]; }
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }
  function badge(sev, text) {
    return el("span", "badge badge-" + (sev === "warning" ? "warning" : sev === "error" ? "error" : "info"), text);
  }
  function esc(v) { return v === null || v === undefined ? "" : String(v); }
  function csvSafe(v) {
    var t = esc(v);
    if (/^[=+@\t\r]/.test(t)) return "'" + t;
    return t;
  }
  function download(name, text, mime) {
    var blob = new Blob([text], {type: mime});
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 0);
  }
  function localize(code, message, detail) {
    var tpl = ES_MESSAGES[code];
    if (!tpl) return message;
    var d = String(detail || "").split("|");
    return tpl.replace("{d1}", d[0] || "").replace("{d2}", d[1] || "")
              .replace("{d3}", d[2] || "");
  }

  // KPI pills (values update from the ACTIVE sheet; sheet count is project-wide)
  var kpiMap = [
    ["records", "Records", "Registros"], ["components", "Components", "Componentes"],
    ["wires", "Wires", "Cables"], ["nets", "Nets", "Nets"],
    ["coils_solved", "Coils Solved", "Bobinas Resueltas"],
    ["plc_inputs_mapped", "PLC Inputs", "Entradas PLC"],
    ["plc_outputs_mapped", "PLC Outputs", "Salidas PLC"],
    ["pneumatic_links", "Cyl. Links", "Enlaces Cil."],
    ["bom_groups", "BOM Groups", "Grupos BOM"],
    ["xref", "Xref", "Ref."],
    ["seq_steps", "Seq Steps", "Pasos Sec."],
    ["total_error", "Errors", "Errores", "kpi-error", "!"],
    ["total_warning", "Warnings", "Avisos", "kpi-warning", "\u25b2"],
    ["total_info", "Info", "Info", "kpi-info", "\u25c6"]
  ];
  var kpis = document.getElementById("kpis");
  kpiMap.forEach(function (k) {
    var pill = el("span", "kpi");
    if (k[3]) {
      pill.dataset.sevClass = k[3];
      pill.appendChild(el("span", "kpi-icon", k[4]));
    }
    var lbl = el("span", "kpi-lbl", k[1]);
    lbl.dataset.en = k[1]; lbl.dataset.es = k[2];
    pill.appendChild(lbl);
    var val = el("span", "kpi-val", 0);
    val.dataset.kpi = k[0];
    pill.appendChild(val);
    kpis.appendChild(pill);
  });
  if (multiSheet) {
    var totalPill = el("span", "kpi");
    var lbl = el("span", "kpi-lbl", "Sheets");
    lbl.dataset.en = "Sheets"; lbl.dataset.es = "Hojas";
    totalPill.appendChild(lbl);
    totalPill.appendChild(el("span", "kpi-val", payload.sheets.length));
    kpis.appendChild(totalPill);
  }
  function updateKpis() {
    var sh = sheet();
    var summary = sh.summary || {};
    var seqSteps = (sh.pneumatic_sequence && sh.pneumatic_sequence.steps)
      ? sh.pneumatic_sequence.steps.length
      : 0;
    var derived = {
      bom_groups: summary.bom_groups !== undefined
        ? summary.bom_groups
        : (sh.bom_groups || []).length,
      xref: summary.xref !== undefined
        ? summary.xref
        : (sh.xref || []).length,
      seq_steps: seqSteps,
      total_error: (summary.findings_error || 0) + (summary.lint_error || 0),
      total_warning: (summary.findings_warning || 0) + (summary.lint_warning || 0),
      total_info: (summary.findings_info || 0) + (summary.lint_info || 0)
    };
    kpis.querySelectorAll("[data-kpi]").forEach(function (node) {
      var key = node.dataset.kpi;
      var value = Object.prototype.hasOwnProperty.call(derived, key)
        ? derived[key]
        : (summary[key] !== undefined ? summary[key] : 0);
      node.textContent = value;
      var pill = node.parentElement;
      if (pill && key === "seq_steps") {
        pill.style.display = Number(value) > 0 ? "" : "none";
      }
      if (pill && pill.dataset.sevClass) {
        pill.classList.toggle(pill.dataset.sevClass, Number(value) > 0);
      }
    });
  }

  function table(headers, rows, monoCols) {
    var card = el("div", "card");
    var tableEl = document.createElement("table");
    var thead = document.createElement("thead");
    var trh = document.createElement("tr");
    headers.forEach(function (h) {
      trh.appendChild(el("th", monoCols && monoCols.indexOf(h) >= 0 ? "mono" : "", h));
    });
    thead.appendChild(trh);
    tableEl.appendChild(thead);
    var tbody = document.createElement("tbody");
    rows.forEach(function (row) {
      var tr = document.createElement("tr");
      row.forEach(function (cell, ci) {
        var td = el("td", monoCols && monoCols.indexOf(headers[ci]) >= 0 ? "mono" : "");
        if (cell && cell.__badge) { td.appendChild(badge(cell.sev, cell.text)); }
        else if (cell && cell.__loc) {
          td.dataset.lintCode = cell.code;
          td.dataset.lintMessage = cell.message;
          td.dataset.lintDetail = cell.detail || "";
          td.textContent = cell.message;
        }
        else { td.textContent = esc(cell); }
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    tableEl.appendChild(tbody);
    card.appendChild(tableEl);
    return card;
  }

  function renderComponents() {
    var wrap = el("div");
    var groups = sheet().bom_groups || [];
    var gCard = el("div", "card");
    var gHead = el("div", "card-head");
    var gTitle = el("span", "card-title", "BOM Summary by Type Code");
    gTitle.dataset.en = "BOM Summary by Type Code";
    gTitle.dataset.es = "Resumen BOM por tipo";
    gHead.appendChild(gTitle);
    gHead.appendChild(el("span", "pill", groups.length));
    gCard.appendChild(gHead);
    var gRows = groups.map(function (g) {
      return [g.type_code, g.family, g.count, g.unlabeled_count,
        (g.tags || []).join("; ") || "-"];
    });
    if (!gRows.length) {
      gRows = [["-", "-", 0, 0, "-"]];
    }
    gCard.appendChild(table(["Type", "Family", "Qty", "Unlabeled", "Tags"],
      gRows, ["Type", "Tags"]));
    wrap.appendChild(gCard);
    var rows = sheet().components.map(function (c) {
      return [c.rec_id, c.type_code, c.label, c.description,
        c.x, c.y, c.w, c.h, c.net1, c.net2,
        {__badge: true, sev: c.mapped ? "info" : "warning",
          text: c.mapped ? "MAPPED" : "UNMAPPED"}];
    });
    wrap.appendChild(table(["rec_id", "type_code", "label", "description", "x", "y", "w", "h",
      "net1", "net2", "status"], rows, ["type_code", "label", "x", "y"]));
    return wrap;
  }

  function renderNetlist() {
    var rows = sheet().nets.map(function (n) {
      return [n.net_id, n.name || (n.rail || "-"), n.points.length,
        n.wire_idxs.join(", "),
        n.pins.map(function (p) { return (p.label || p.type_code) + ":" + p.pin; }).join(", ") || "-"];
    });
    return table(["net_id", "name", "points", "wire_idxs", "pins"], rows, ["name", "wire_idxs"]);
  }

  function renderPlcIo() {
    var wrap = el("div");
    var rows = (sheet().plc_io || []).map(function (ch) {
      return [ch.plc_label + " (" + ch.plc_type + ")", ch.terminal,
        {__badge: true, sev: ch.direction === "output" ? "warning" : "info",
          text: ch.direction.toUpperCase()},
        ch.field_device || "-", ch.pneumatic || "-", ch.logic_usage,
        {__badge: true, sev: ch.mapped ? "info" : "warning",
          text: ch.mapped ? "MAPPED" : "UNWIRED"}];
    });
    if (!rows.length) {
      rows = [["-", "-", {__badge: true, sev: "info", text: "NONE"},
        "-", "-", "no PLC module terminals wired on this sheet", "-"]];
    }
    wrap.appendChild(table(["plc", "terminal", "dir", "field device",
      "pneumatic link", "logic usage", "status"], rows, ["terminal", "field device"]));
    var eqs = (sheet().equations || []).filter(function (e) { return e.solved; });
    if (eqs.length) {
      var card = el("div", "card");
      var head = el("div", "card-head");
      var t1 = el("span", "card-title", "Boolean / ST Rung Equations");
      t1.dataset.en = "Boolean / ST Rung Equations";
      t1.dataset.es = "Ecuaciones de Rung Booleanas / ST";
      head.appendChild(t1);
      var controls = el("div", "hdr-right");
      var seg = el("div", "seg");
      var btnLad = el("button", logicMode === "lad" ? "active" : "", "LAD");
      var btnFbd = el("button", logicMode === "fbd" ? "active" : "", "FBD");
      seg.appendChild(btnLad);
      seg.appendChild(btnFbd);
      controls.appendChild(seg);
      controls.appendChild(el("span", "pill", eqs.length + " / " + (sheet().equations || []).length));
      head.appendChild(controls);
      card.appendChild(head);
      var well = el("pre", "st-well");
      well.textContent = eqs.map(function (e) { return e.st; }).join("\n");
      card.appendChild(well);
      var svgList = el("div", "logic-svg-list");
      function refreshLogicSvgs() {
        btnLad.classList.toggle("active", logicMode === "lad");
        btnFbd.classList.toggle("active", logicMode === "fbd");
        var src = document.querySelector(
          '#logic-svg-store [data-logic-sheet="' + activeIdx + '"][data-logic-mode="' + logicMode + '"]'
        );
        svgList.replaceChildren();
        if (src) {
          Array.prototype.forEach.call(src.children, function (node) {
            svgList.appendChild(node.cloneNode(true));
          });
        }
      }
      btnLad.addEventListener("click", function () { logicMode = "lad"; refreshLogicSvgs(); });
      btnFbd.addEventListener("click", function () { logicMode = "fbd"; refreshLogicSvgs(); });
      refreshLogicSvgs();
      card.appendChild(svgList);
      wrap.appendChild(card);
    }
    var links = sheet().pneumatic_links || [];
    if (links.length) {
      var card2 = el("div", "card");
      var head2 = el("div", "card-head");
      var t2 = el("span", "card-title", "Pneumatic Cross-Reference");
      t2.dataset.en = "Pneumatic Cross-Reference";
      t2.dataset.es = "Referencia Cruzada Neumatica";
      head2.appendChild(t2);
      head2.appendChild(el("span", "pill", links.length));
      card2.appendChild(head2);
      var rows2 = links.map(function (pl) {
        return [pl.device_label,
          {__badge: true, sev: "info", text: pl.device_kind === "solenoid" ? "SOLENOID" : "LIMIT SW"},
          pl.cylinders.map(function (c) { return c.label + " (" + c.role + ")"; }).join(", "),
          pl.plc_terminal || "-", pl.logic_usage];
      });
      card2.appendChild(table(["device", "kind", "cylinders (role)", "plc", "logic usage"],
        rows2, ["device", "cylinders (role)"]));
      wrap.appendChild(card2);
    }
    var seq = sheet().pneumatic_sequence;
    if (seq && seq.cylinders && seq.cylinders.length) {
      var card3 = el("div", { className: "card" });
      var head3 = el("div", { className: "card-head" });
      head3.appendChild(el("h3", null, lang === "es" ? "Secuencia neumatica de movimiento" : "Pneumatic Sequence of Motion"));
      head3.appendChild(el("span", { className: "badge " + (seq.notation ? "info" : "warning") },
        seq.notation || (lang === "es" ? "Sin movimiento" : "No motion")));
      card3.appendChild(head3);
      if (seq.steps && seq.steps.length) {
        var metaText = (seq.trigger_input ? ("Trigger: " + seq.trigger_input + "  ") : "")
          + (seq.cyclic ? (lang === "es" ? "[Ciclico]" : "[Cyclic]") : "");
        if (metaText) card3.appendChild(el("div", { className: "seq-meta", style: "margin:0 0 8px 0;font-size:12px;opacity:.85" }, metaText));
        var rows3 = seq.steps.map(function (st) {
          var lims = Object.keys(st.limit_states || {}).sort().map(function (k) {
            return k + "=" + (st.limit_states[k] ? "1" : "0");
          }).join(" ");
          return [String(st.step_index), st.notation || st.actions.join(", "),
            (st.active_outputs || []).join(", ") || "-",
            (st.active_relays || []).join(", ") || "-",
            lims || "-"];
        });
        card3.appendChild(table(["Step", "Actions", "Active Outputs", "Active Relays", "Limit States"],
          rows3, ["Actions", "Active Outputs", "Active Relays"]));
      }
      wrap.appendChild(card3);
    }
    wrap.appendChild(renderXrefCard());
    return wrap;
  }

  function renderXrefCard() {
    var rowsAll = sheet().xref || [];
    var card = el("div", "card");
    var head = el("div", "card-head");
    var title = el("span", "card-title", "Label Cross-Reference");
    title.dataset.en = "Label Cross-Reference";
    title.dataset.es = "Referencia cruzada";
    head.appendChild(title);
    head.appendChild(el("span", "pill", rowsAll.length));
    var filter = el("input", "xref-filter");
    filter.type = "text";
    filter.dataset.phEn = "Filter labels, nets, connections...";
    filter.dataset.phEs = "Filtrar etiquetas, nets, conexiones...";
    filter.placeholder = filter.dataset.phEn;
    filter.setAttribute("aria-label", "Cross-reference filter");
    head.appendChild(filter);
    card.appendChild(head);
    var body = el("div");
    card.appendChild(body);
    function rebuild() {
      var q = filter.value.trim().toLowerCase();
      var rows = rowsAll.filter(function (x) {
        if (!q) return true;
        var hay = (x.label + " " + x.families.join(" ") + " " + x.type_codes.join(" ")
          + " " + x.nets.join(" ") + " " + x.connected_labels.join(" ")).toLowerCase();
        return hay.indexOf(q) >= 0;
      }).map(function (x) {
        return [x.label, x.component_count, x.families.join("; "),
          x.nets.join("; ") || "-", x.connected_labels.join("; ") || "-"];
      });
      if (!rows.length) {
        rows = [["-", 0, "-", "-", "-"]];
      }
      body.replaceChildren(table(["label", "count", "families", "nets", "connected labels"],
        rows, ["label", "nets", "connected labels"]));
    }
    filter.addEventListener("input", rebuild);
    rebuild();
    return card;
  }

  function renderLint() {
    var parseRows = (sheet().findings || []).map(function (f) {
      return [f.code, {__badge: true, sev: f.severity, text: f.severity.toUpperCase()},
        {__loc: true, code: f.code, message: f.message, detail: f.detail}];
    });
    var lintRows = (sheet().lint_findings || []).map(function (f) {
      return [f.code, {__badge: true, sev: f.severity, text: f.severity.toUpperCase()},
        {__loc: true, code: f.code, message: f.message, detail: f.detail}];
    });
    if (!parseRows.length && !lintRows.length) {
      parseRows = [["-", {__badge: true, sev: "info", text: "CLEAN"},
        {__loc: true, code: "", message: "No findings", detail: ""}]];
    }
    var wrap = el("div");
    if (parseRows.length) {
      var c1 = el("div", "card");
      var h1 = el("div", "card-head");
      var t1 = el("span", "card-title", "Parse & Netlist Findings");
      t1.dataset.en = "Parse & Netlist Findings"; t1.dataset.es = "Hallazgos de Parse y Netlist";
      h1.appendChild(t1);
      c1.appendChild(h1);
      c1.appendChild(table(["code", "severity", "message"], parseRows, ["code"]));
      wrap.appendChild(c1);
    }
    if (lintRows.length) {
      var c2 = el("div", "card");
      var h2 = el("div", "card-head");
      var t2 = el("span", "card-title", "Rule-Based Lint");
      t2.dataset.en = "Rule-Based Lint"; t2.dataset.es = "Lint Basado en Reglas";
      h2.appendChild(t2);
      c2.appendChild(h2);
      c2.appendChild(table(["code", "severity", "message"], lintRows, ["code"]));
      wrap.appendChild(c2);
    }
    return wrap;
  }

  // Project-wide exports (ALL sheets; sheet column + ST headers when multi)
  function renderExport() {
    var wrap = el("div", "export-btns");
    function btn(textEn, textEs, fn, primary) {
      var b = el("button", primary ? "btn-primary" : "", textEn);
      b.dataset.en = textEn; b.dataset.es = textEs;
      b.addEventListener("click", fn);
      wrap.appendChild(b);
    }
    btn("Download project.json", "Descargar project.json", function () {
      download("project.json", JSON.stringify(payload, null, 2), "application/json");
    }, true);
    btn("Download bom.csv", "Descargar bom.csv", function () {
      var lines = [];
      if (multiSheet) lines.push(["sheet", "rec_id", "type_code", "label", "family",
        "description", "x", "y", "net1", "net2"].join(","));
      else lines.push(["rec_id", "type_code", "label", "family", "description", "x", "y",
        "net1", "net2"].join(","));
      payload.sheets.forEach(function (sh) {
        sh.components.forEach(function (c) {
          var row = [c.rec_id, c.type_code, c.label, c.family, c.description, c.x, c.y,
            c.net1, c.net2].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          lines.push(row.join(","));
        });
      });
      download("bom.csv", lines.join("\n"), "text/csv");
    });
    btn("Download bom_grouped.csv", "Descargar bom_grouped.csv", function () {
      var lines = [];
      if (multiSheet) lines.push(["sheet", "type_code", "family", "description",
        "count", "unlabeled_count", "tags"].join(","));
      else lines.push(["type_code", "family", "description", "count",
        "unlabeled_count", "tags"].join(","));
      payload.sheets.forEach(function (sh) {
        (sh.bom_groups || []).forEach(function (g) {
          var row = [g.type_code, g.family, g.description, g.count,
            g.unlabeled_count, (g.tags || []).join("; ")].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          lines.push(row.join(","));
        });
      });
      download("bom_grouped.csv", lines.join("\n"), "text/csv");
    });
    btn("Download plc_io.csv", "Descargar plc_io.csv", function () {
      var lines = [];
      if (multiSheet) lines.push(["sheet", "plc", "terminal", "direction", "field_device",
        "field_device_type", "net", "pneumatic", "logic_usage", "mapped"].join(","));
      else lines.push(["plc", "terminal", "direction", "field_device", "field_device_type",
        "net", "pneumatic", "logic_usage", "mapped"].join(","));
      payload.sheets.forEach(function (sh) {
        (sh.plc_io || []).forEach(function (ch) {
          var row = [ch.plc_label, ch.terminal, ch.direction, ch.field_device,
            ch.field_device_type, ch.net, ch.pneumatic, ch.logic_usage,
            ch.mapped ? "yes" : "no"].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          lines.push(row.join(","));
        });
      });
      download("plc_io.csv", lines.join("\n"), "text/csv");
    });
    btn("Download xref.csv", "Descargar xref.csv", function () {
      var lines = [];
      if (multiSheet) lines.push(["sheet", "label", "component_count", "families",
        "type_codes", "nets", "connected_labels"].join(","));
      else lines.push(["label", "component_count", "families", "type_codes",
        "nets", "connected_labels"].join(","));
      payload.sheets.forEach(function (sh) {
        (sh.xref || []).forEach(function (x) {
          var row = [x.label, x.component_count, x.families.join("; "),
            x.type_codes.join("; "), x.nets.join("; "),
            x.connected_labels.join("; ")].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          lines.push(row.join(","));
        });
      });
      download("xref.csv", lines.join("\n"), "text/csv");
    });
    btn("Download sequence.csv", "Descargar sequence.csv", function () {
      var lines = [];
      if (multiSheet) lines.push(["sheet", "step_index", "notation", "actions", "active_outputs", "active_relays", "limit_states"].join(","));
      else lines.push(["step_index", "notation", "actions", "active_outputs", "active_relays", "limit_states"].join(","));
      payload.sheets.forEach(function (sh) {
        var seq = sh.pneumatic_sequence || {};
        (seq.steps || []).forEach(function (st) {
          var lims = Object.keys(st.limit_states || {}).sort().map(function (k) {
            return k + "=" + (st.limit_states[k] ? "1" : "0");
          }).join("; ");
          var row = [st.step_index, st.notation, (st.actions || []).join(", "),
            (st.active_outputs || []).join(", "), (st.active_relays || []).join(", "), lims].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          lines.push(row.join(","));
        });
      });
      download("sequence.csv", lines.join("\n"), "text/csv");
    });
    btn("Download logic.st", "Descargar logic.st", function () {
      var out = [];
      payload.sheets.forEach(function (sh, i) {
        if (multiSheet) out.push("(* Sheet " + (i + 1) + ": " + sh.source + " *)");
        out.push("(* open-cimu rung equations - " + sh.source + " *)");
        (sh.equations || []).forEach(function (e) {
          out.push(e.solved ? e.st : "(* " + e.coil_label + ": unsolved rung *)");
        });
      });
      download("logic.st", out.join("\n") + "\n", "text/plain");
    });
    btn("Download plcopen.xml", "Descargar plcopen.xml", function () {
      var node = document.getElementById("cimu-plcopen");
      var xmlText = node ? (JSON.parse(node.textContent).xml || "") : "";
      download("plcopen.xml", xmlText, "application/xml");
    });
    var note = el("p", "", "CSV cells are formula-neutralized (=, +, -, @ prefixes).");
    note.dataset.en = "CSV cells are formula-neutralized (=, +, -, @ prefixes).";
    note.dataset.es = "Las celdas CSV se neutralizan contra inyeccion de formulas (=, +, -, @).";
    note.style.cssText = "color:var(--ink-secondary);font-size:12px;width:100%;margin:0";
    wrap.appendChild(note);
    return wrap;
  }

  var renderers = {
    components: renderComponents, netlist: renderNetlist, plcio: renderPlcIo,
    lint: renderLint, export: renderExport
  };

  // Sheet selector: switches the active sheet across ALL tabs + header KPIs
  var sheetSelect = document.getElementById("sheet-select");
  function buildSheetOptions() {
    sheetSelect.replaceChildren();
    payload.sheets.forEach(function (sh, i) {
      var prefix = lang === "es" ? "Hoja " : "Sheet ";
      var opt = el("option", "", prefix + (i + 1) + ": " + sh.source);
      opt.value = String(i);
      sheetSelect.appendChild(opt);
    });
    sheetSelect.value = String(activeIdx);
  }
  function switchSheet(idx) {
    activeIdx = idx;
    updateKpis();
    document.querySelectorAll("[data-sheet-index]").forEach(function (node) {
      node.style.display = Number(node.dataset.sheetIndex) === activeIdx ? "" : "none";
    });
    Object.keys(renderers).forEach(function (tid) {
      var panel = document.getElementById("panel-" + tid);
      panel.replaceChildren(renderers[tid]());
    });
    localizeLintMessages();
  }
  sheetSelect.addEventListener("change", function () {
    switchSheet(Number(sheetSelect.value));
  });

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
    localizeLintMessages();
    try { localStorage.setItem("cimu-lang", lang); } catch (e) { /* private mode */ }
  }
  var savedLang = null;
  try { savedLang = localStorage.getItem("cimu-lang"); } catch (e) { /* private mode */ }
  setLang(savedLang === "es" ? "es" : "en");
  document.getElementById("lang-en").addEventListener("click", function () { setLang("en"); });
  document.getElementById("lang-es").addEventListener("click", function () { setLang("es"); });

  // Sync theme/language from outer GitHub Pages shell
  window.addEventListener("message", function (ev) {
    var msg = ev && ev.data;
    if (!msg || typeof msg !== "object") return;
    if (msg.type === "open-cimu-theme" && (msg.theme === "light" || msg.theme === "dark")) {
      setTheme(msg.theme);
    } else if (msg.type === "open-cimu-lang" && (msg.lang === "en" || msg.lang === "es")) {
      setLang(msg.lang);
    }
  });

  // init: selector hidden for single-sheet projects
  sheetSelect.hidden = !multiSheet;
  buildSheetOptions();
  switchSheet(0);
})();
