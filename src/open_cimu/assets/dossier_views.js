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
