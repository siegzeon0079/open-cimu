(function () {
  "use strict";
  var ES_MESSAGES = __ES_MESSAGES__;
  var payload = JSON.parse(document.getElementById("cimu-data").textContent);
  var multiSheet = payload.sheets.length > 1;
  var activeIdx = 0;
  var lang = "en";
  var activeTab = "schematics";
  var logicMode = "lad";
  var isEmbedded = document.documentElement.dataset.embed === "1";
  try {
    isEmbedded = isEmbedded || window.self !== window.top;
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
      plc_io: (sh.plc_io || []).length,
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
