(function () {
  "use strict";
  var select = document.getElementById("demo-select");
  var exportSelect = document.getElementById("export-select");
  var viewer = document.getElementById("viewer");
  var dropZone = document.getElementById("drop-zone");
  var fileInput = document.getElementById("file-input");
  var VERSION = "__VERSION__";
  var WHEEL_URL = "__WHEEL_URL__";
  var PYODIDE_JS = "https://cdn.jsdelivr.net/pyodide/v0.27.3/full/pyodide.js";
  var PYODIDE_INDEX = PYODIDE_JS.slice(0, PYODIDE_JS.lastIndexOf("/") + 1);
  var IDLE_EN = "Drop a .cad, extensionless CADe_SIMU*, or .zip archive here, or click to select";
  var IDLE_ES = "Suelta un archivo .cad, CADe_SIMU* sin extensión o .zip " +
                "aquí, o haz clic para seleccionar";
  var currentSrc = "__FIRST_SRC__";
  var root = document.documentElement;
  var lang = "en";
  var statusKind = "idle";
  var statusDetail = "";
  var runtimePromise = null;
  var blobUrl = null;
  var loadSeq = 0;

  function currentTheme() {
    return root.dataset.theme === "dark" ? "dark" : "light";
  }

  function syncThemeToIframe(theme) {
    if (viewer.contentWindow) {
      viewer.contentWindow.postMessage({type: "open-cimu-theme", theme: theme}, "*");
    }
  }

  function syncLangToIframe(newLang) {
    if (viewer.contentWindow) {
      viewer.contentWindow.postMessage({type: "open-cimu-lang", lang: newLang}, "*");
    }
  }

  function currentLayout() {
    return document.documentElement.dataset.layout === "compact" ? "compact" : "classic";
  }

  function prepareEmbeddedHtml(html) {
    return html.replace(/<html\b([^>]*)>/i, function (_, attributes) {
      var preserved = attributes.replace(
        /\s+(?:lang|data-embed|data-theme|data-layout)="[^"]*"/gi,
        ""
      );
      return '<html' + preserved + ' data-embed="1" lang="' + lang
        + '" data-theme="' + currentTheme() + '" data-layout="' + currentLayout() + '">';
    });
  }

  function syncLayoutToIframe(layout) {
    if (viewer.contentWindow) {
      viewer.contentWindow.postMessage({type: "open-cimu-layout", layout: layout}, "*");
    }
  }

  viewer.addEventListener("load", function () {
    syncThemeToIframe(currentTheme());
    syncLangToIframe(lang);
    syncLayoutToIframe(currentLayout());
  });

  function statusText() {
    if (statusKind === "loading") {
      return lang === "es" ? "Cargando el runtime de Python…" : "Loading Python runtime…";
    }
    if (statusKind === "parsing") {
      return (lang === "es" ? "Analizando " : "Parsing ") + statusDetail + "…";
    }
    if (statusKind === "loaded") {
      return (lang === "es" ? "Cargado " : "Loaded ") + statusDetail;
    }
    if (statusKind === "error") {
      return statusDetail;
    }
    return lang === "es" ? IDLE_ES : IDLE_EN;
  }

  function renderStatus() {
    dropZone.textContent = statusText();
  }

  function setStatus(kind, detail) {
    statusKind = kind;
    statusDetail = detail || "";
    renderStatus();
  }

  function revokeBlob() {
    if (blobUrl) {
      URL.revokeObjectURL(blobUrl);
      blobUrl = null;
    }
  }

  function showDemo(src) {
    loadSeq += 1;
    revokeBlob();
    currentSrc = src;
    viewer.src = src + "?embed=1&v=" + VERSION;
  }

  select.addEventListener("change", function () {
    if (!select.value) return;
    setStatus("idle");
    showDemo(select.value);
  });

  exportSelect.addEventListener("change", function () {
    var fmt = exportSelect.value;
    exportSelect.value = "";
    if (!fmt) return;
    if (fmt === "standalone") {
      window.open(currentSrc, "_blank", "noopener,noreferrer");
      return;
    }
    if (viewer.contentWindow) {
      viewer.contentWindow.postMessage({type: "open-cimu-export", format: fmt}, "*");
    }
  });

  /* Lazy Pyodide loader: zero CDN requests until a file is actually dropped.
     The bundled wheel is fetched from this same site and unpacked into /tmp on
     the Pyodide filesystem — pure stdlib, no external build tools or index. */
  function loadRuntime() {
    if (runtimePromise) return runtimePromise;
    runtimePromise = new Promise(function (resolve, reject) {
      var script = document.createElement("script");
      script.src = PYODIDE_JS;
      script.async = true;
      script.onload = function () {
        if (typeof window.loadPyodide !== "function") {
          reject(new Error("Pyodide loader not found in the CDN response"));
          return;
        }
        window.loadPyodide({ indexURL: PYODIDE_INDEX }).then(resolve, reject);
      };
      script.onerror = function () {
        reject(new Error("Could not load the Python runtime from the CDN"));
      };
      document.head.appendChild(script);
    }).then(function (py) {
      return fetch(WHEEL_URL).then(function (resp) {
        if (!resp.ok) {
          throw new Error("Could not fetch the bundled open-cimu wheel (HTTP " + resp.status + ")");
        }
        return resp.arrayBuffer();
      }).then(function (bytes) {
        py.FS.writeFile("/tmp/open_cimu.whl", new Uint8Array(bytes));
        return py.runPythonAsync(
          __PY_BOOTSTRAP__
        ).then(function () {
          return py;
        });
      });
    });
    runtimePromise.catch(function () {
      runtimePromise = null;  /* a later drop may retry the runtime load */
    });
    return runtimePromise;
  }

  function baseName(name) {
    var text = String(name);
    var cut = Math.max(text.lastIndexOf("/"), text.lastIndexOf("\\"));
    var base = cut === -1 ? text : text.slice(cut + 1);
    return base || "upload.cad";
  }

  function handleFile(file) {
    var seq = ++loadSeq;
    var name = baseName(file.name);
    setStatus(runtimePromise ? "parsing" : "loading", name);
    loadRuntime().then(function (py) {
      if (seq !== loadSeq) return null;
      setStatus("parsing", name);
      return file.arrayBuffer().then(function (bytes) {
        if (seq !== loadSeq) return null;
        var path = "/tmp/" + name;
        py.FS.writeFile(path, new Uint8Array(bytes));
        try {
          py.globals.set("_cimu_path", path);
          py.globals.set("_cimu_display", name);
          return py.runPython("_cimu_report(_cimu_path, _cimu_display)");
        } finally {
          py.FS.unlink(path);
        }
      });
    }).then(function (html) {
      if (seq !== loadSeq || html === null) return;
      revokeBlob();
      blobUrl = URL.createObjectURL(new Blob([prepareEmbeddedHtml(html)], { type: "text/html" }));
      currentSrc = blobUrl;
      select.value = "";
      viewer.src = blobUrl;
      setStatus("loaded", name);
    }).catch(function (err) {
      if (seq !== loadSeq) return;
      var message = err && err.message ? String(err.message) : String(err);
      setStatus("error", message);
    });
  }

  ["dragenter", "dragover"].forEach(function (type) {
    dropZone.addEventListener(type, function (e) {
      e.preventDefault();
      dropZone.classList.add("dragover");
    });
  });
  ["dragleave", "drop"].forEach(function (type) {
    dropZone.addEventListener(type, function (e) {
      e.preventDefault();
      dropZone.classList.remove("dragover");
    });
  });
  dropZone.addEventListener("drop", function (e) {
    var files = e.dataTransfer && e.dataTransfer.files;
    if (files && files.length) handleFile(files[0]);
  });
  dropZone.addEventListener("keydown", function (e) {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      fileInput.click();
    }
  });
  fileInput.addEventListener("change", function () {
    if (fileInput.files && fileInput.files.length) handleFile(fileInput.files[0]);
    fileInput.value = "";  /* re-selecting the same file must re-trigger */
  });
  /* Never let a missed drop navigate the whole page away to the file. */
  window.addEventListener("dragover", function (e) { e.preventDefault(); }, true);
  window.addEventListener("drop", function (e) { e.preventDefault(); }, true);

  function setTheme(theme) {
    var normalized = theme === "dark" ? "dark" : "light";
    root.dataset.theme = normalized;
    try { localStorage.setItem("cimu-theme", normalized); } catch (e) { /* ignore */ }
    syncThemeToIframe(normalized);
  }
  var savedTheme = null;
  try { savedTheme = localStorage.getItem("cimu-theme"); } catch (e) { /* ignore */ }
  setTheme(savedTheme === "dark" ? "dark" : "light");
  document.getElementById("theme-toggle").addEventListener("click", function () {
    setTheme(currentTheme() === "dark" ? "light" : "dark");
  });

  function setLayout(layout) {
    var normalized = layout === "compact" ? "compact" : "classic";
    document.documentElement.dataset.layout = normalized;
    document.getElementById("layout-classic").classList.toggle("active", normalized === "classic");
    document.getElementById("layout-compact").classList.toggle("active", normalized === "compact");
    try { localStorage.setItem("cimu-layout", normalized); } catch (e) { /* ignore */ }
    syncLayoutToIframe(normalized);
  }
  var savedLayout = null;
  try { savedLayout = localStorage.getItem("cimu-layout"); } catch (e) { /* ignore */ }
  setLayout(savedLayout === "compact" ? "compact" : "classic");
  document.getElementById("layout-classic").addEventListener("click", function () { setLayout("classic"); });
  document.getElementById("layout-compact").addEventListener("click", function () { setLayout("compact"); });

  function setLang(newLang) {
    lang = newLang === "es" ? "es" : "en";
    document.querySelectorAll("[data-en]").forEach(function (node) {
      node.textContent = lang === "es" ? node.dataset.es : node.dataset.en;
    });
    document.documentElement.lang = lang;
    document.getElementById("lang-en").classList.toggle("active", lang === "en");
    document.getElementById("lang-es").classList.toggle("active", lang === "es");
    try { localStorage.setItem("cimu-lang", lang); } catch (e) { /* ignore */ }
    renderStatus();
    syncLangToIframe(lang);
  }
  var savedLang = null;
  try { savedLang = localStorage.getItem("cimu-lang"); } catch (e) { /* ignore */ }
  setLang(savedLang === "es" ? "es" : "en");
  document.getElementById("lang-en").addEventListener("click", function () { setLang("en"); });
  document.getElementById("lang-es").addEventListener("click", function () { setLang("es"); });
  /* Sync immediately on wiring too, in case the iframe loaded from cache
     before the load listener was attached. */
  syncThemeToIframe(currentTheme());
  syncLangToIframe(lang);
  syncLayoutToIframe(currentLayout());
})();
