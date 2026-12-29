/* Solaris LAB-02 Board Engine (v1.2.1 — Zero innerHTML, Zero eval, Zero CDN) */
(function () {
  "use strict";

  const state = {
    data: null,
    mode: "full",
    layout: "auto",
    activeLayer: "all",
    selectedId: null,
  };

  function clearChildren(el) {
    while (el && el.firstChild) {
      el.removeChild(el.firstChild);
    }
  }

  function createEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  }

  function createSvgEl(tag, attrs) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    if (attrs) {
      Object.keys(attrs).forEach((k) => el.setAttribute(k, String(attrs[k])));
    }
    return el;
  }

  function readBootstrapState() {
    const node = document.getElementById("offline-bootstrap-state");
    if (!node) return null;
    try {
      return JSON.parse(node.textContent || "{}");
    } catch {
      return null;
    }
  }

  function resolveEffectiveLayout() {
    if (state.layout === "a3" || state.layout === "a0") return state.layout;
    return window.innerWidth >= 2200 ? "a0" : "a3";
  }

  function setStatus(msg) {
    const banner = document.getElementById("activeFocusBanner");
    if (banner) banner.textContent = msg;
  }

  function updateVisibilityBadge() {
    const badge = document.getElementById("visibilityBadge");
    if (!badge) return;
    if (state.mode === "meeting") {
      badge.textContent = "Tryb Spotkanie (Zero prywatnych kanarków)";
      badge.className = "badge badge-meeting";
      document.body.setAttribute("data-visibility", "meeting");
    } else {
      badge.textContent = "Tryb Pełny (Syntetyczny podgląd lokalny)";
      badge.className = "badge badge-full";
      document.body.setAttribute("data-visibility", "full");
    }
  }

  function renderMetrics() {
    const strip = document.getElementById("metricsItems");
    if (!strip || !state.data) return;
    clearChildren(strip);
    const items = state.data.items || [];
    const archCount = items.filter((x) => x.item_type === "ARCH").length;
    const taskCount = items.filter((x) => x.item_type === "TASK").length;
    const privCount = items.filter((x) => x.visibility_zone !== "MEETING_SAFE").length;
    const rev = state.data.revision || 1;
    const entries = [
      ["Rewizja", `v${rev}`],
      ["Węzły", `${items.length}`],
      ["Architektura", `${archCount}`],
      ["Zadania", `${taskCount}`],
      ["Krawędzie", `${(state.data.edges || []).length}`],
      ["Strefa prywatna", `${privCount}`],
    ];
    entries.forEach(([label, val]) => {
      const span = createEl("span", "metric-pill");
      span.appendChild(document.createTextNode(`${label}: `));
      span.appendChild(createEl("strong", "", val));
      strip.appendChild(span);
    });
  }

  function getFilteredItems() {
    const items = (state.data && state.data.items) || [];
    if (state.activeLayer === "tasks") return items.filter((x) => x.item_type === "TASK");
    if (state.activeLayer === "arch") return items.filter((x) => x.item_type === "ARCH");
    return items;
  }

  function buildItemCard(item) {
    const isPriv = item.visibility_zone !== "MEETING_SAFE";
    const cls = ["node-card", item.item_type === "ARCH" ? "type-arch" : "type-task"];
    if (isPriv) cls.push("zone-private");
    const card = createEl("div", cls.join(" "));
    card.setAttribute("data-item-id", item.id);
    card.appendChild(createEl("div", "node-card-title", item.title_pl || item.id));
    if (item.exec_symbol) {
      card.appendChild(createEl("div", "node-card-symbol", item.exec_symbol));
    }
    if (item.summary) {
      card.appendChild(createEl("div", "node-card-summary", item.summary));
    }
    card.addEventListener("click", () => {
      state.selectedId = item.id;
      renderDetailDrawer();
    });
    return card;
  }

  function renderA3Board(container, items) {
    clearChildren(container);
    const cols = ((state.data.profile && state.data.profile.columns) || []).filter((c) => c && c.key);
    const templateCols = `170px repeat(${Math.max(1, cols.length)}, minmax(220px, 1fr))`;

    const matrix = createEl("div", "a3-matrix");
    const hdrRow = createEl("div", "a3-header-row");
    hdrRow.style.gridTemplateColumns = templateCols;

    const scaleHdr = createEl("div", "a3-col-header");
    scaleHdr.appendChild(createEl("div", "col-title", "Poziom skali (P9–P1)"));
    scaleHdr.appendChild(createEl("div", "col-symbol", "ScaleHierarchy"));
    hdrRow.appendChild(scaleHdr);

    cols.forEach((col) => {
      const box = createEl("div", "a3-col-header");
      box.style.borderTop = `3px solid ${col.color || "#38bdf8"}`;
      box.appendChild(createEl("div", "col-title", col.label_pl || col.key));
      box.appendChild(createEl("div", "col-symbol", col.exec_symbol || col.key));
      hdrRow.appendChild(box);
    });
    matrix.appendChild(hdrRow);

    const levels = (state.data.scale_levels || []).slice().sort((a, b) => Number(b.level) - Number(a.level));
    levels.forEach((sl) => {
      const row = createEl("div", "a3-scale-row");
      row.style.gridTemplateColumns = templateCols;

      const lbl = createEl("div", "a3-level-label");
      lbl.style.borderLeft = `4px solid ${sl.color || "#94a3b8"}`;
      lbl.appendChild(createEl("div", "a3-level-code", `P${sl.level}`));
      lbl.appendChild(createEl("div", "a3-level-name", sl.name_pl || sl.label_pl || ""));
      row.appendChild(lbl);

      cols.forEach((col) => {
        const cell = createEl("div", "a3-cell");
        const cellItems = items.filter((it) => Number(it.level) === Number(sl.level) && it.project_col === col.key);
        cellItems.forEach((it) => cell.appendChild(buildItemCard(it)));
        row.appendChild(cell);
      });
      matrix.appendChild(row);
    });
    container.appendChild(matrix);
  }

  function renderA0Board(container, items) {
    clearChildren(container);
    const cols = ((state.data.profile && state.data.profile.columns) || []).filter((c) => c && c.key);
    const colIndex = {};
    cols.forEach((c, idx) => { colIndex[c.key] = idx; });

    const width = Math.max(1500, 220 + cols.length * 420);
    const height = 1680;
    const svg = createSvgEl("svg", {
      viewBox: `0 0 ${width} ${height}`,
      width: String(width),
      height: String(height),
      role: "img",
      "aria-label": "Mapa architektoniczna Solaris LAB-02 P9-P1",
    });
    svg.appendChild(createSvgEl("rect", { width, height, fill: "#0b1120", rx: 8 }));

    const levels = (state.data.scale_levels || []).slice().sort((a, b) => Number(b.level) - Number(a.level));
    levels.forEach((sl) => {
      const by = 110 + (9 - Number(sl.level)) * 165;
      svg.appendChild(createSvgEl("rect", { x: 20, y: by, width: width - 40, height: 150, rx: 10, fill: "rgba(30,41,59,0.45)", stroke: "#1e293b" }));
      const txt = createSvgEl("text", { x: 40, y: by + 30, fill: sl.color || "#38bdf8", "font-size": 14, "font-weight": 700 });
      txt.textContent = `P${sl.level} · ${sl.name_pl || ""}`;
      svg.appendChild(txt);
    });

    cols.forEach((c, idx) => {
      const cx = 190 + idx * 420;
      const t = createSvgEl("text", { x: cx, y: 78, fill: c.color || "#38bdf8", "font-size": 15, "font-weight": 700 });
      t.textContent = c.label_pl || c.key;
      svg.appendChild(t);
    });

    const posMap = {};
    const rowCounters = {};
    items.forEach((it) => {
      const cIdx = colIndex[it.project_col] !== undefined ? colIndex[it.project_col] : 0;
      const lvl = Number(it.level) || 1;
      const key = `${lvl}_${cIdx}`;
      const off = rowCounters[key] || 0;
      rowCounters[key] = off + 1;
      posMap[it.id] = { x: 190 + cIdx * 420, y: 128 + (9 - lvl) * 165 + off * 100, w: 360, h: 86 };
    });

    (state.data.edges || []).forEach((e) => {
      const p1 = posMap[e.source];
      const p2 = posMap[e.target];
      if (!p1 || !p2) return;
      svg.appendChild(createSvgEl("line", {
        x1: p1.x + p1.w / 2,
        y1: p1.y + p1.h,
        x2: p2.x + p2.w / 2,
        y2: p2.y,
        stroke: "#475569",
        "stroke-width": 2,
      }));
    });

    items.forEach((it) => {
      const p = posMap[it.id];
      const g = createSvgEl("g", { style: "cursor:pointer" });
      g.appendChild(createSvgEl("rect", {
        x: p.x, y: p.y, width: p.w, height: p.h, rx: 8,
        fill: it.visibility_zone !== "MEETING_SAFE" ? "#451a03" : "#1e293b",
        stroke: it.item_type === "ARCH" ? "#38bdf8" : "#34d399",
        "stroke-width": 1.5,
      }));
      const t1 = createSvgEl("text", { x: p.x + 12, y: p.y + 28, fill: "#f8fafc", "font-size": 12.5, "font-weight": 700 });
      t1.textContent = it.title_pl || it.id;
      const t2 = createSvgEl("text", { x: p.x + 12, y: p.y + 50, fill: "#93c5fd", "font-size": 11, "font-family": "monospace" });
      t2.textContent = it.exec_symbol || "";
      const t3 = createSvgEl("text", { x: p.x + 12, y: p.y + 70, fill: "#cbd5e1", "font-size": 10.5 });
      t3.textContent = it.summary || "";
      g.appendChild(t1);
      g.appendChild(t2);
      g.appendChild(t3);
      g.addEventListener("click", () => {
        state.selectedId = it.id;
        renderDetailDrawer();
      });
      svg.appendChild(g);
    });

    container.appendChild(svg);
  }

  function renderContradictions(container) {
    clearChildren(container);
    const list = createEl("div", "panel-list");
    (state.data.contradictions || []).forEach((c) => {
      const card = createEl("div", "info-card");
      card.appendChild(createEl("h3", "", `[${c.sev || "INFO"}] ${c.title || c.id}`));
      card.appendChild(createEl("p", "", c.desc || ""));
      if (c.fix) card.appendChild(createEl("p", "", `Rozwiązanie: ${c.fix}`));
      list.appendChild(card);
    });
    container.appendChild(list);
  }

  function renderWaves(container) {
    clearChildren(container);
    const list = createEl("div", "panel-list");
    (state.data.waves || []).forEach((w) => {
      const card = createEl("div", "info-card");
      card.appendChild(createEl("h3", "", w.title || w.id));
      card.appendChild(createEl("p", "", w.goal || ""));
      card.appendChild(createEl("p", "", `Rola wykonawcza: ${w.agent_model || "-"} · Zadania: ${(w.task_ids || []).join(", ")}`));
      list.appendChild(card);
    });
    container.appendChild(list);
  }

  function renderDetailDrawer() {
    const drawer = document.getElementById("detailDrawer");
    if (!drawer || !state.data) return;
    const item = (state.data.items || []).find((x) => x.id === state.selectedId);
    if (!item) {
      drawer.classList.add("hidden");
      clearChildren(drawer);
      return;
    }
    drawer.classList.remove("hidden");
    clearChildren(drawer);
    drawer.appendChild(createEl("h2", "", `P${item.level} · ${item.title_pl || item.id}`));
    drawer.appendChild(createEl("p", "node-card-symbol", `Symbol: ${item.exec_symbol || "-"} · Strefa: ${item.visibility_zone}`));
    drawer.appendChild(createEl("p", "", item.context_extended || item.summary || ""));
    drawer.appendChild(createEl("p", "", `Status decyzji: ${(item.human_decision && item.human_decision.status) || "PENDING"}`));

    const actions = createEl("div", "detail-actions");
    const btnApprove = createEl("button", "primary-action", "Zatwierdź decyzję");
    btnApprove.addEventListener("click", () => updateDecision(item.id, "APPROVED"));
    const btnOverride = createEl("button", "secondary-action", "Świadome odstępstwo");
    btnOverride.addEventListener("click", () => updateDecision(item.id, "OVERRIDDEN"));
    const btnClose = createEl("button", "secondary-action", "Zamknij");
    btnClose.addEventListener("click", () => {
      state.selectedId = null;
      renderDetailDrawer();
    });
    actions.appendChild(btnApprove);
    actions.appendChild(btnOverride);
    actions.appendChild(btnClose);
    drawer.appendChild(actions);
  }

  async function updateDecision(itemId, statusVal) {
    const items = (state.data && state.data.items) || [];
    const target = items.find((x) => x.id === itemId);
    if (!target) return;
    target.human_decision = {
      status: statusVal,
      action: statusVal,
      note: "",
      decided_at: new Date().toISOString(),
      decided_by: "Operator",
    };
    try {
      const resp = await fetch("/api/save-state", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ base_revision: state.data.revision, items: state.data.items }),
      });
      if (resp.ok) {
        const res = await resp.json();
        state.data.revision = res.revision;
        setStatus(`Zapisano decyzję (${statusVal}) — nowa rewizja v${res.revision}.`);
      } else {
        setStatus(`Stan zaktualizowany lokalnie (HTTP ${resp.status}).`);
      }
    } catch {
      setStatus(`Tryb offline: decyzja (${statusVal}) zapisana w bieżącym widoku.`);
    }
    renderAll();
  }

  function renderAll() {
    if (!state.data) return;
    updateVisibilityBadge();
    renderMetrics();
    const effLayout = resolveEffectiveLayout();
    document.body.setAttribute("data-layout", effLayout);

    const a3El = document.getElementById("a3BoardContainer");
    const a0El = document.getElementById("a0BoardContainer");
    const extraEl = document.getElementById("extraPanelContainer");

    document.getElementById("btnModeFull").classList.toggle("active", state.mode === "full");
    document.getElementById("btnModeMeeting").classList.toggle("active", state.mode === "meeting");
    document.getElementById("btnLayoutAuto").classList.toggle("active", state.layout === "auto");
    document.getElementById("btnLayoutA3").classList.toggle("active", state.layout === "a3");
    document.getElementById("btnLayoutA0").classList.toggle("active", state.layout === "a0");

    ["tabLayerTasks", "tabLayerArch", "tabLayerAll", "tabLayerContradictions", "tabLayerWaves"].forEach((id) => {
      const btn = document.getElementById(id);
      if (btn) btn.classList.remove("active");
    });
    const tabMap = {
      tasks: "tabLayerTasks",
      arch: "tabLayerArch",
      all: "tabLayerAll",
      contradictions: "tabLayerContradictions",
      waves: "tabLayerWaves",
    };
    const activeTabBtn = document.getElementById(tabMap[state.activeLayer]);
    if (activeTabBtn) activeTabBtn.classList.add("active");

    if (state.activeLayer === "contradictions") {
      a3El.classList.add("hidden");
      a0El.classList.add("hidden");
      extraEl.classList.remove("hidden");
      renderContradictions(extraEl);
    } else if (state.activeLayer === "waves") {
      a3El.classList.add("hidden");
      a0El.classList.add("hidden");
      extraEl.classList.remove("hidden");
      renderWaves(extraEl);
    } else {
      extraEl.classList.add("hidden");
      const items = getFilteredItems();
      if (effLayout === "a0") {
        a3El.classList.add("hidden");
        a0El.classList.remove("hidden");
        renderA0Board(a0El, items);
      } else {
        a0El.classList.add("hidden");
        a3El.classList.remove("hidden");
        renderA3Board(a3El, items);
      }
    }
    renderDetailDrawer();
  }

  async function loadModeFromServer(mode) {
    state.mode = mode;
    try {
      const resp = await fetch(`/api/state?mode=${encodeURIComponent(mode)}`, { cache: "no-store" });
      if (resp.ok) {
        state.data = await resp.json();
        setStatus(
          mode === "meeting"
            ? "Załadowano zredagowany widok Spotkanie bezpośrednio z serwera (Zero wycieków prywatnych kanarków)."
            : "Załadowano pełny syntetyczny widok lokalny z serwera."
        );
        renderAll();
        return;
      }
      setStatus(`Błąd pobierania trybu ${mode} (HTTP ${resp.status}).`);
    } catch {
      const boot = readBootstrapState();
      if (boot) {
        state.data = boot;
        setStatus("Uruchomiono offline ze spójnego stanu osadzonego w dokumencie HTML.");
        renderAll();
      }
    }
  }

  async function commitDecisions() {
    try {
      const resp = await fetch("/api/commit-decisions", { method: "POST" });
      if (resp.ok) {
        const res = await resp.json();
        setStatus(`Zapisano potwierdzenie decyzji SHA-256: ${String(res.sha256 || "").slice(0, 16)}…`);
      } else {
        setStatus(`Nie udało się zapisać potwierdzenia decyzji (HTTP ${resp.status}).`);
      }
    } catch {
      setStatus("Tryb offline: potwierdzenie decyzji wymaga uruchomionego serwera lokalnego.");
    }
  }

  function wireControls() {
    document.getElementById("btnModeFull").addEventListener("click", () => loadModeFromServer("full"));
    document.getElementById("btnModeMeeting").addEventListener("click", () => loadModeFromServer("meeting"));
    document.getElementById("btnLayoutAuto").addEventListener("click", () => { state.layout = "auto"; renderAll(); });
    document.getElementById("btnLayoutA3").addEventListener("click", () => { state.layout = "a3"; renderAll(); });
    document.getElementById("btnLayoutA0").addEventListener("click", () => { state.layout = "a0"; renderAll(); });
    document.getElementById("tabLayerTasks").addEventListener("click", () => { state.activeLayer = "tasks"; renderAll(); });
    document.getElementById("tabLayerArch").addEventListener("click", () => { state.activeLayer = "arch"; renderAll(); });
    document.getElementById("tabLayerAll").addEventListener("click", () => { state.activeLayer = "all"; renderAll(); });
    document.getElementById("tabLayerContradictions").addEventListener("click", () => { state.activeLayer = "contradictions"; renderAll(); });
    document.getElementById("tabLayerWaves").addEventListener("click", () => { state.activeLayer = "waves"; renderAll(); });
    document.getElementById("btnCommitDecisions").addEventListener("click", commitDecisions);
    window.addEventListener("resize", () => {
      if (state.layout === "auto") renderAll();
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    state.data = readBootstrapState();
    wireControls();
    if (state.data) renderAll();
    loadModeFromServer("full");
  });

  window.SolarisLab02 = {
    switchMode: (m) => loadModeFromServer(m),
    switchLayer: (l) => { state.activeLayer = l; renderAll(); },
    switchLayout: (lay) => { state.layout = lay; renderAll(); },
  };
})();
