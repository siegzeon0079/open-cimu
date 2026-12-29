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
  function cloneRestoredSvg(svgEl) {
    // Clone an inline (header-cropped) schematic SVG and restore its original
    // viewBox/height + <g class="svg-hdr"> banner so exports are complete.
    var clone = svgEl.cloneNode(true);
    var vb = svgEl.getAttribute("data-orig-viewbox");
    if (vb) clone.setAttribute("viewBox", vb);
    var oh = svgEl.getAttribute("data-orig-height");
    if (oh) clone.setAttribute("height", oh);
    var hdr = clone.querySelector(".svg-hdr");
    if (hdr) hdr.removeAttribute("style");
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    var cs = getComputedStyle(document.documentElement);
    var xml = new XMLSerializer().serializeToString(clone);
    xml = xml.replace(/var\((--[a-zA-Z0-9-]+)(?:,\s*([^)]+))?\)/g, function (_, v, fb) {
      var val = cs.getPropertyValue(v).trim();
      return val || (fb ? fb.trim() : "#000000");
    });
    return xml;
  }
  function restoredSize(svgEl) {
    var vb = svgEl.getAttribute("data-orig-viewbox") || svgEl.getAttribute("viewBox") || "";
    var parts = vb.split(/[\s,]+/).map(Number);
    if (parts.length === 4 && parts[2] > 0 && parts[3] > 0) {
      return { w: parts[2], h: parts[3] };
    }
    var rect = svgEl.getBoundingClientRect();
    return { w: rect.width || 800, h: rect.height || 400 };
  }
  function svgToCanvas(svgEl, done) {
    var xml = cloneRestoredSvg(svgEl);
    var size = restoredSize(svgEl);
    // CSP-safe: the dossier policy blocks blob: URLs under img-src, so embed
    // the SVG as a data: URL instead (allowed via img-src data:).
    var url = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(xml);
    var img = new Image();
    img.onload = function () {
      var scale = 2;  // HiDPI
      var canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(size.w * scale));
      canvas.height = Math.max(1, Math.round(size.h * scale));
      var ctx = canvas.getContext("2d");
      var cs = getComputedStyle(document.documentElement);
      ctx.fillStyle = cs.getPropertyValue("--svg-bg").trim() || "#FFFFFF";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.scale(scale, scale);
      ctx.drawImage(img, 0, 0, size.w, size.h);
      done(canvas);
    };
    img.onerror = function () { done(null); };
    img.src = url;
  }
  function saveSvgAsPng(svgEl, filename, btn) {
    if (!svgEl) return;
    svgToCanvas(svgEl, function (canvas) {
      if (!canvas) {
        if (btn) {
          btn.textContent = lang === "es" ? "Fallo al guardar" : "Save failed";
          setTimeout(function () {
            btn.textContent = lang === "es" ? btn.dataset.es : btn.dataset.en;
          }, 1200);
        }
        return;
      }
      var a = document.createElement("a");
      a.href = canvas.toDataURL("image/png");
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { a.remove(); }, 0);
    });
  }
  function copySvgAsPng(svgEl, btn) {
    if (!svgEl) return;
    function flash(ok) {
      if (!btn) return;
      btn.textContent = ok
        ? (lang === "es" ? "Copiado" : "Copied")
        : (lang === "es" ? "Fallo al copiar" : "Copy failed");
      setTimeout(function () {
        btn.textContent = lang === "es" ? btn.dataset.es : btn.dataset.en;
      }, 1200);
    }
    svgToCanvas(svgEl, function (canvas) {
      if (!canvas || !navigator.clipboard || typeof ClipboardItem === "undefined") {
        flash(false);
        return;
      }
      canvas.toBlob(function (blob) {
        if (!blob) { flash(false); return; }
        navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]).then(
          function () { flash(true); },
          function () { flash(false); }
        );
      }, "image/png");
    });
  }
  function downloadSvg(svgEl, filename) {
    if (!svgEl) return;
    download(filename, cloneRestoredSvg(svgEl), "image/svg+xml;charset=utf-8");
  }
  function localize(code, message, detail) {
    var tpl = ES_MESSAGES[code];
    if (!tpl) return message;
    var d = String(detail || "").split("|");
    return tpl.replace("{d1}", d[0] || "").replace("{d2}", d[1] || "")
              .replace("{d3}", d[2] || "");
  }

  // KPI metadata: the full 14-metric set drives the Compact Overview grid;
  // the Classic header shows a trimmed, count-first subset.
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
  var classicKpiKeys = [
    "components", "nets", "coils_solved", "plc_io", "bom_groups", "seq_steps",
    "total_error", "total_warning", "total_info"
  ];
  var kpis = document.getElementById("kpis");
  function kpiMeta(key) {
    if (key === "plc_io") return ["plc_io", "PLC I/O", "E/S PLC"];
    for (var i = 0; i < kpiMap.length; i++) {
      if (kpiMap[i][0] === key) return kpiMap[i];
    }
    return null;
  }
  function buildHeaderPill(meta) {
    var pill = el("span", "kpi");
    if (meta[3]) {
      pill.dataset.sevClass = meta[3];
      pill.appendChild(el("span", "kpi-icon", meta[4]));
    }
    var val = el("span", "kpi-val", 0);
    val.dataset.kpi = meta[0];
    pill.appendChild(val);
    var lbl = el("span", "kpi-lbl", meta[1]);
    lbl.dataset.en = meta[1]; lbl.dataset.es = meta[2];
    pill.appendChild(lbl);
    return pill;
  }
  classicKpiKeys.forEach(function (key) {
    var meta = kpiMeta(key);
    if (meta) kpis.appendChild(buildHeaderPill(meta));
  });
  if (multiSheet) {
    var sheetsPill = el("span", "kpi");
    sheetsPill.appendChild(el("span", "kpi-val", payload.sheets.length));
    var sheetsLbl = el("span", "kpi-lbl", "Sheets");
    sheetsLbl.dataset.en = "Sheets"; sheetsLbl.dataset.es = "Hojas";
    sheetsPill.appendChild(sheetsLbl);
    kpis.appendChild(sheetsPill);
  }
  function kpiValueFactory(sh) {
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
      plc_io: (summary.plc_inputs_mapped || 0) + (summary.plc_outputs_mapped || 0),
      total_error: (summary.findings_error || 0) + (summary.lint_error || 0),
      total_warning: (summary.findings_warning || 0) + (summary.lint_warning || 0),
      total_info: (summary.findings_info || 0) + (summary.lint_info || 0)
    };
    return function (key) {
      if (Object.prototype.hasOwnProperty.call(derived, key)) return derived[key];
      return summary[key] !== undefined ? summary[key] : 0;
    };
  }
  function updateKpis() {
    var valueFor = kpiValueFactory(sheet());
    kpis.querySelectorAll("[data-kpi]").forEach(function (node) {
      var key = node.dataset.kpi;
      var value = valueFor(key);
      node.textContent = value;
      var pill = node.parentElement;
      if (pill && key === "seq_steps") {
        pill.style.display = Number(value) > 0 ? "" : "none";
      }
      if (pill && pill.dataset.sevClass) {
        pill.classList.add(pill.dataset.sevClass);
      }
    });
  }
  function updateSubtitle() {
    var sub = document.getElementById("dossier-sub");
    if (!sub) return;
    var count = payload.sheets.length;
    if (lang === "es") {
      sub.textContent = "open-cimu Dossier ISA-101 \u00b7 CADe_SIMU \u00b7 "
        + count + (count === 1 ? " hoja" : " hojas");
    } else {
      sub.textContent = "open-cimu ISA-101 Dossier \u00b7 CADe_SIMU \u00b7 "
        + count + (count === 1 ? " sheet" : " sheets");
    }
  }
  function updateTabLabels() {
    var sh = sheet();
    var counts = {
      schematics: payload.sheets.length,
      components: (sh.components || []).length,
      netlist: (sh.nets || []).length,
      plcio: (sh.plc_io || []).length,
      lint: (sh.findings || []).length + (sh.lint_findings || []).length
    };
    document.querySelectorAll(".tab-btn").forEach(function (btn) {
      var tid = btn.dataset.tab;
      var base = lang === "es" ? btn.dataset.es : btn.dataset.en;
      if (!base) return;
      if (Object.prototype.hasOwnProperty.call(counts, tid)) {
        btn.textContent = base + " (" + counts[tid] + ")";
      } else {
        btn.textContent = base;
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
      var saveAllBtn = el("button", "save-png-btn", lang === "es" ? "Guardar PNG" : "Save PNG");
      saveAllBtn.type = "button";
      saveAllBtn.dataset.en = "Save PNG";
      saveAllBtn.dataset.es = "Guardar PNG";
      controls.appendChild(saveAllBtn);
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
          Array.prototype.forEach.call(src.children, function (node, idx) {
            var wrapRung = el("div", "rung-svg-wrap");
            var bar = el("div", "rung-svg-bar");
            var cloned = node.cloneNode(true);
            var btnSave = el("button", "save-png-btn", lang === "es" ? "Guardar PNG" : "Save PNG");
            btnSave.type = "button";
            btnSave.dataset.en = "Save PNG";
            btnSave.dataset.es = "Guardar PNG";
            btnSave.addEventListener("click", function () {
              saveSvgAsPng(cloned, "sheet" + (activeIdx + 1) + "_rung" + (idx + 1) + "_" + logicMode + ".png", btnSave);
            });
            bar.appendChild(btnSave);
            wrapRung.appendChild(bar);
            wrapRung.appendChild(cloned);
            svgList.appendChild(wrapRung);
          });
        }
      }
      saveAllBtn.addEventListener("click", function () {
        var firstSvg = svgList.querySelector("svg");
        saveSvgAsPng(firstSvg, "sheet" + (activeIdx + 1) + "_rung1_" + logicMode + ".png", saveAllBtn);
      });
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
  function exportFormat(format) {
    if (format === "dossier.html") {
      download("dossier.html", "<!DOCTYPE html>\n" + document.documentElement.outerHTML, "text/html");
    } else if (format === "project.json") {
      download("project.json", JSON.stringify(payload, null, 2), "application/json");
    } else if (format === "bom.csv") {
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
    } else if (format === "bom_grouped.csv") {
      var glines = [];
      if (multiSheet) glines.push(["sheet", "type_code", "family", "description",
        "count", "unlabeled_count", "tags"].join(","));
      else glines.push(["type_code", "family", "description", "count",
        "unlabeled_count", "tags"].join(","));
      payload.sheets.forEach(function (sh) {
        (sh.bom_groups || []).forEach(function (g) {
          var row = [g.type_code, g.family, g.description, g.count,
            g.unlabeled_count, (g.tags || []).join("; ")].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          glines.push(row.join(","));
        });
      });
      download("bom_grouped.csv", glines.join("\n"), "text/csv");
    } else if (format === "plc_io.csv") {
      var plines = [];
      if (multiSheet) plines.push(["sheet", "plc", "terminal", "direction", "field_device",
        "field_device_type", "net", "pneumatic", "logic_usage", "mapped"].join(","));
      else plines.push(["plc", "terminal", "direction", "field_device", "field_device_type",
        "net", "pneumatic", "logic_usage", "mapped"].join(","));
      payload.sheets.forEach(function (sh) {
        (sh.plc_io || []).forEach(function (ch) {
          var row = [ch.plc_label, ch.terminal, ch.direction, ch.field_device,
            ch.field_device_type, ch.net, ch.pneumatic, ch.logic_usage,
            ch.mapped ? "yes" : "no"].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          plines.push(row.join(","));
        });
      });
      download("plc_io.csv", plines.join("\n"), "text/csv");
    } else if (format === "xref.csv") {
      var xlines = [];
      if (multiSheet) xlines.push(["sheet", "label", "component_count", "families",
        "type_codes", "nets", "connected_labels"].join(","));
      else xlines.push(["label", "component_count", "families", "type_codes",
        "nets", "connected_labels"].join(","));
      payload.sheets.forEach(function (sh) {
        (sh.xref || []).forEach(function (x) {
          var row = [x.label, x.component_count, x.families.join("; "),
            x.type_codes.join("; "), x.nets.join("; "),
            x.connected_labels.join("; ")].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          xlines.push(row.join(","));
        });
      });
      download("xref.csv", xlines.join("\n"), "text/csv");
    } else if (format === "sequence.csv") {
      var slines = [];
      if (multiSheet) slines.push(["sheet", "step_index", "notation", "actions", "active_outputs", "active_relays", "limit_states"].join(","));
      else slines.push(["step_index", "notation", "actions", "active_outputs", "active_relays", "limit_states"].join(","));
      payload.sheets.forEach(function (sh) {
        var seq = sh.pneumatic_sequence || {};
        (seq.steps || []).forEach(function (st) {
          var lims = Object.keys(st.limit_states || {}).sort().map(function (k) {
            return k + "=" + (st.limit_states[k] ? "1" : "0");
          }).join("; ");
          var row = [st.step_index, st.notation, (st.actions || []).join(", "),
            (st.active_outputs || []).join(", "), (st.active_relays || []).join(", "), lims].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          slines.push(row.join(","));
        });
      });
      download("sequence.csv", slines.join("\n"), "text/csv");
    } else if (format === "logic.st") {
      var out = [];
      payload.sheets.forEach(function (sh, i) {
        if (multiSheet) out.push("(* Sheet " + (i + 1) + ": " + sh.source + " *)");
        out.push("(* open-cimu rung equations - " + sh.source + " *)");
        (sh.equations || []).forEach(function (e) {
          out.push(e.solved ? e.st : "(* " + e.coil_label + ": unsolved rung *)");
        });
      });
      download("logic.st", out.join("\n") + "\n", "text/plain");
    } else if (format === "plcopen.xml") {
      var node = document.getElementById("cimu-plcopen");
      var xmlText = node ? (JSON.parse(node.textContent).xml || "") : "";
      download("plcopen.xml", xmlText, "application/xml");
    }
  }
  function renderExport() {
    var wrap = el("div", "export-btns");
    function btn(textEn, textEs, fn, primary) {
      var b = el("button", primary ? "btn-primary" : "", textEn);
      b.dataset.en = textEn; b.dataset.es = textEs;
      b.addEventListener("click", fn);
      wrap.appendChild(b);
    }
    btn("Download project.json", "Descargar project.json", function () { exportFormat("project.json"); }, true);
    btn("Download bom.csv", "Descargar bom.csv", function () { exportFormat("bom.csv"); });
    btn("Download bom_grouped.csv", "Descargar bom_grouped.csv", function () { exportFormat("bom_grouped.csv"); });
    btn("Download plc_io.csv", "Descargar plc_io.csv", function () { exportFormat("plc_io.csv"); });
    btn("Download xref.csv", "Descargar xref.csv", function () { exportFormat("xref.csv"); });
    btn("Download sequence.csv", "Descargar sequence.csv", function () { exportFormat("sequence.csv"); });
    btn("Download logic.st", "Descargar logic.st", function () { exportFormat("logic.st"); });
    btn("Download plcopen.xml", "Descargar plcopen.xml", function () { exportFormat("plcopen.xml"); });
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
    updateSubtitle();
    document.querySelectorAll("[data-sheet-index]").forEach(function (node) {
      node.style.display = Number(node.dataset.sheetIndex) === activeIdx ? "" : "none";
    });
    Object.keys(renderers).forEach(function (tid) {
      var panel = document.getElementById("panel-" + tid);
      panel.replaceChildren(renderers[tid]());
    });
    updateTabLabels();
    localizeLintMessages();
    updateCompactKpis();
    updateCompactSections();
  }
  sheetSelect.addEventListener("change", function () {
    switchSheet(Number(sheetSelect.value));
  });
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
