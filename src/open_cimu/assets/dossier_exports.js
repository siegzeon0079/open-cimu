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
