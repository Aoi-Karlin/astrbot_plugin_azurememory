/* Cognitive layer page: raw evidence tags, relation edges and beliefs.
 *
 * Loaded as a standalone page script (not part of the bundled app) so the
 * dashboard build can stay untouched. It registers its own copy through
 * window.lmRegisterMessages and talks to the plugin through the page bridge.
 */
(() => {
  const MESSAGES = {
    "nav.cognition": { zh: "认知层", en: "Cognition", ru: "Когниция", ja: "認知層" },
    "cognition.title": { zh: "认知层 · 记忆档案", en: "Cognition · Memory Records", ru: "Когниция · Записи памяти", ja: "認知層・記憶記録" },
    "cognition.subtitle": { zh: "底层证据保留原文与标签，上层认知由关系边与信念构成。", en: "Episodic evidence keeps raw text and tags; cognition is built from relation edges and beliefs.", ru: "Эпизодические свидетельства хранят текст и теги; когниция строится из связей и убеждений.", ja: "出来事の証拠は原文とタグを保持し、認知は関係と信念から構成されます。" },
    "cognition.search": { zh: "搜索记忆内容或 ID", en: "Search memory text or ID", ru: "Поиск по тексту или ID", ja: "記憶テキストまたはIDで検索" },
    "cognition.listTitle": { zh: "原始记录", en: "Raw records", ru: "Сырые записи", ja: "生の記録" },
    "cognition.selectHint": { zh: "从左侧选择一条记忆，查看它的标签与关联。", en: "Pick a memory on the left to inspect its tags and links.", ru: "Выберите запись слева, чтобы увидеть теги и связи.", ja: "左の記録を選んでタグと関連を確認します。" },
    "cognition.evidence": { zh: "底层证据", en: "Episodic evidence", ru: "Эпизодические свидетельства", ja: "出来事の証拠" },
    "cognition.tags": { zh: "标签", en: "Tags", ru: "Теги", ja: "タグ" },
    "cognition.atoms": { zh: "记忆原子", en: "Memory atoms", ru: "Атомы памяти", ja: "記憶原子" },
    "cognition.relationsTitle": { zh: "关系边", en: "Relation edges", ru: "Связи", ja: "関係の辺" },
    "cognition.relationsOut": { zh: "这条记忆指向", en: "This memory points to", ru: "Эта запись указывает на", ja: "この記憶が指す先" },
    "cognition.relationsIn": { zh: "指向这条记忆", en: "Pointing to this memory", ru: "Указывают на эту запись", ja: "この記憶を指す" },
    "cognition.beliefsTitle": { zh: "信念", en: "Beliefs", ru: "Убеждения", ja: "信念" },
    "cognition.beliefsFromMemory": { zh: "由这条记忆作为证据", en: "Evidence from this memory", ru: "На основе этой записи", ja: "この記憶を根拠とする" },
    "cognition.beliefsScope": { zh: "同一作用域的高置信信念", en: "Top beliefs in this scope", ru: "Ведущие убеждения области", ja: "同一スコープの高信頼信念" },
    "cognition.overview": { zh: "关系总览", en: "Relation overview", ru: "Обзор связей", ja: "関係の概要" },
    "cognition.memoryId": { zh: "记忆", en: "Memory", ru: "Запись", ja: "記憶" },
    "cognition.empty": { zh: "暂无记录", en: "No records", ru: "Нет записей", ja: "記録なし" },
    "cognition.noRelations": { zh: "这条记忆还没有关系边。", en: "No relation edges for this memory yet.", ru: "У этой записи пока нет связей.", ja: "この記憶にはまだ関係がありません。" },
    "cognition.noBeliefs": { zh: "还没有由它形成的信念。", en: "No beliefs formed from it yet.", ru: "Убеждений пока нет.", ja: "まだ信念はありません。" },
    "cognition.noAtoms": { zh: "没有分类原子。", en: "No atoms.", ru: "Атомов нет.", ja: "原子はありません。" },
    "cognition.loadFailed": { zh: "加载失败：{0}", en: "Load failed: {0}", ru: "Ошибка загрузки: {0}", ja: "読み込み失敗: {0}" },
    "cognition.importance": { zh: "重要性", en: "Importance", ru: "Важность", ja: "重要度" },
    "cognition.type": { zh: "类型", en: "Type", ru: "Тип", ja: "種別" },
    "cognition.scope": { zh: "作用域", en: "Scope", ru: "Область", ja: "スコープ" },
    "cognition.status": { zh: "状态", en: "Status", ru: "Статус", ja: "状態" },
    "cognition.visibility": { zh: "可见性", en: "Visibility", ru: "Видимость", ja: "可視性" },
    "cognition.persona": { zh: "人格", en: "Persona", ru: "Персона", ja: "ペルソナ" },
    "cognition.topics": { zh: "主题", en: "Topics", ru: "Темы", ja: "話題" },
    "cognition.participants": { zh: "参与者", en: "Participants", ru: "Участники", ja: "参加者" },
    "cognition.facts": { zh: "关键事实", en: "Key facts", ru: "Ключевые факты", ja: "重要事実" },
    "cognition.supersededBy": { zh: "被取代于", en: "Superseded by", ru: "Заменено на", ja: "置換元" },
    "cognition.confidence": { zh: "置信度", en: "Confidence", ru: "Уверенность", ja: "確信度" },
    "cognition.predictionError": { zh: "预测误差", en: "Prediction error", ru: "Ошибка предсказания", ja: "予測誤差" },
    "cognition.updated": { zh: "更新于", en: "Updated", ru: "Обновлено", ja: "更新日時" },
    "cognition.time": { zh: "时间", en: "Time", ru: "Время", ja: "時刻" },
    "cognition.reason": { zh: "原因", en: "Reason", ru: "Причина", ja: "理由" },
    "cognition.count": { zh: "共 {0} 条", en: "{0} total", ru: "Всего {0}", ja: "全 {0} 件" },
    "cognition.filterActive": { zh: "筛选：{0} · {1} 条记忆 / {2} 条关系", en: "Filter: {0} · {1} memories / {2} edges", ru: "Фильтр: {0} · {1} записей / {2} связей", ja: "絞り込み: {0} · {1} 件の記憶 / {2} 件の関係" },
    "cognition.clearFilter": { zh: "清除筛选", en: "Clear filter", ru: "Сбросить фильтр", ja: "絞り込み解除" },
    "cognition.loadMore": { zh: "加载更多", en: "Load more", ru: "Загрузить ещё", ja: "さらに読み込む" },
    "cognition.filterEmpty": { zh: "该关系类型下暂无记忆", en: "No memories with this relation yet", ru: "Нет записей с этой связью", ja: "この関係の記憶はまだありません" },
  };

  const STATE = {
    ready: false,
    selected: null,
    keyword: "",
    relation: "",
    page: 1,
    hasMore: false,
    total: 0,
    loading: false,
    items: [],
    overview: null,
  };

  function t(key, ...args) {
    return window.t ? window.t(key, ...args) : key;
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function bridge() {
    return window.AstrBotPluginPage || window.AstrBotPluginView;
  }

  async function apiGet(path, params = {}) {
    const api = bridge();
    if (!api) throw new Error("Bridge not available");
    const response = await api.apiGet("page/" + String(path).replace(/^\/+/, ""), params);
    if (response && response.status === "error") {
      throw new Error(response.message || "request failed");
    }
    return response && Object.prototype.hasOwnProperty.call(response, "data")
      ? response.data
      : response;
  }

  function fmtTime(value) {
    if (value === null || value === undefined || value === "") return "";
    let seconds = Number(value);
    if (!Number.isFinite(seconds)) return String(value);
    if (seconds > 1e12) seconds /= 1000;
    const date = new Date(seconds * 1000);
    if (Number.isNaN(date.getTime())) return String(value);
    return date.toLocaleString();
  }

  function fmtScore(value) {
    const num = Number(value);
    if (!Number.isFinite(num)) return "-";
    return num.toFixed(2);
  }

  function chip(text, tone) {
    return el("span", "cog-chip" + (tone ? " " + tone : ""), text);
  }

  function sectionTitle(text, extra) {
    const row = el("div", "cog-section-title");
    row.appendChild(el("span", "", text));
    if (extra) row.appendChild(el("small", "", extra));
    return row;
  }

  function emptyState(text) {
    return el("div", "cog-empty", text);
  }

  function kvRows(container, rows) {
    const grid = el("div", "cog-kv");
    rows.forEach(([key, value]) => {
      if (value === null || value === undefined || value === "" ) return;
      if (Array.isArray(value) && value.length === 0) return;
      grid.appendChild(el("div", "k", key));
      const v = el("div", "v");
      if (Array.isArray(value)) {
        const chips = el("div", "cog-chips");
        value.forEach((item) => chips.appendChild(chip(String(item))));
        v.appendChild(chips);
      } else {
        v.textContent = String(value);
      }
      grid.appendChild(v);
    });
    container.appendChild(grid);
  }

  function renderOverview() {
    const box = document.getElementById("cog-overview");
    if (!box) return;
    box.textContent = "";
    if (!STATE.overview || !STATE.overview.counts || !STATE.overview.counts.length) {
      box.appendChild(emptyState(t("cognition.empty")));
      return;
    }
    const chips = el("div", "cog-overview-chips");
    STATE.overview.counts.forEach((row) => {
      const active = STATE.relation === row.relation;
      const btn = el(
        "button",
        "cog-chip cog-filter" +
          (active ? " active" : "") +
          (row.relation === "CONTRADICTS" ? " warn" : "")
      );
      btn.type = "button";
      btn.textContent = `${row.relation} ${row.total}`;
      btn.setAttribute("aria-pressed", active ? "true" : "false");
      btn.addEventListener("click", () => toggleRelationFilter(row.relation));
      chips.appendChild(btn);
    });
    box.appendChild(chips);

    if (STATE.relation) {
      const note = el("div", "cog-filter-note");
      const edgeCount = (
        (STATE.overview.counts || []).find((row) => row.relation === STATE.relation) || {}
      ).total || 0;
      note.appendChild(
        el(
          "span",
          "cog-note",
          t("cognition.filterActive", STATE.relation, STATE.total, edgeCount)
        )
      );
      const clear = el("button", "btn btn-ghost btn-sm", t("cognition.clearFilter"));
      clear.type = "button";
      clear.addEventListener("click", () => toggleRelationFilter(STATE.relation));
      note.appendChild(clear);
      box.appendChild(note);
    }
  }

  function toggleRelationFilter(relation) {
    STATE.relation = STATE.relation === relation ? "" : relation;
    STATE.page = 1;
    loadList(true);
    renderOverview();
  }

  function renderList() {
    const list = document.getElementById("cog-list");
    list.textContent = "";
    if (!STATE.items.length) {
      list.appendChild(
        emptyState(STATE.relation ? t("cognition.filterEmpty") : t("cognition.empty"))
      );
      return;
    }
    STATE.items.forEach((item) => {
      const meta = item.metadata || {};
      const card = el("button", "cog-memory");
      card.type = "button";
      card.dataset.id = String(item.id);
      if (STATE.selected === item.id) card.classList.add("active");

      const head = el("div", "cog-memory-head");
      head.appendChild(el("span", "", "#" + item.id));
      head.appendChild(el("span", "", fmtTime(item.created_at)));
      card.appendChild(head);

      card.appendChild(el("div", "cog-memory-text", item.summary || ""));

      const chips = el("div", "cog-chips");
      if (meta.memory_type) chips.appendChild(chip(String(meta.memory_type), "accent"));
      if (meta.importance !== undefined) chips.appendChild(chip("imp " + fmtScore(meta.importance)));
      if (meta.status && meta.status !== "active") chips.appendChild(chip(String(meta.status)));
      if (meta.superseded_by) chips.appendChild(chip("superseded", "warn"));
      if (STATE.relation && item.relation_count) {
        chips.appendChild(
          chip(`${STATE.relation} ${item.relation_count}`, "accent")
        );
      }
      card.appendChild(chips);

      card.addEventListener("click", () => selectMemory(item.id));
      list.appendChild(card);
    });
    if (STATE.hasMore) {
      const more = el("button", "btn btn-secondary btn-sm cog-load-more", t("cognition.loadMore"));
      more.type = "button";
      more.addEventListener("click", () => {
        if (STATE.loading) return;
        STATE.page += 1;
        loadList(false);
      });
      list.appendChild(more);
    }
  }

  function renderDetail(data) {
    const panel = document.getElementById("cog-detail");
    panel.textContent = "";
    if (!data) {
      panel.appendChild(el("div", "cog-empty", t("cognition.selectHint")));
      return;
    }
    const tags = data.tags || {};
    const memory = data.memory || {};

    // 1) raw evidence
    panel.appendChild(sectionTitle(t("cognition.evidence"), "#" + memory.id + " · " + (memory.doc_id || "")));
    panel.appendChild(el("div", "cog-text", memory.text || ""));
    kvRows(panel, [
      [t("cognition.status"), tags.status],
      [t("cognition.importance"), fmtScore(tags.importance)],
      [t("cognition.type"), tags.memory_type],
      [t("cognition.scope"), tags.scope],
      [t("cognition.persona"), tags.persona_id],
      [t("cognition.visibility"), tags.visibility],
      [t("cognition.time"), fmtTime(memory.created_at)],
      [t("cognition.supersededBy"), tags.superseded_by],
    ]);

    // 2) tags
    panel.appendChild(sectionTitle(t("cognition.tags"), tags.summary_schema_version || ""));
    kvRows(panel, [
      [t("cognition.topics"), tags.topics],
      [t("cognition.participants"), tags.participants],
      [t("cognition.facts"), tags.key_facts],
      ["atom types", tags.atom_types],
    ]);

    // 3) atoms
    panel.appendChild(sectionTitle(t("cognition.atoms"), (data.atoms || []).length ? t("cognition.count", (data.atoms || []).length) : ""));
    if (!data.atoms || !data.atoms.length) {
      panel.appendChild(emptyState(t("cognition.noAtoms")));
    } else {
      const box = el("div", "cog-atoms");
      data.atoms.forEach((atom) => {
        const row = el("div", "cog-atom");
        row.appendChild(el("b", "", atom.atom_type || "UNKNOWN"));
        row.appendChild(el("span", "", atom.content || ""));
        box.appendChild(row);
      });
      panel.appendChild(box);
    }

    // 4) relations
    renderRelations(panel, data);

    // 5) beliefs
    renderBeliefs(panel, data);
  }

  function relationRow(rel) {
    const row = el("div", "cog-relation");
    row.appendChild(el("span", "cog-rel-type cog-rel-" + String(rel.relation), rel.relation));

    const body = el("div", "cog-rel-body");
    body.appendChild(el("div", "cog-rel-summary", rel.other_summary || ""));
    const metaBits = [];
    if (rel.confidence !== undefined) metaBits.push(t("cognition.confidence") + " " + fmtScore(rel.confidence));
    if (rel.prediction_error !== undefined) metaBits.push(t("cognition.predictionError") + " " + fmtScore(rel.prediction_error));
    if (rel.reason) metaBits.push(rel.reason);
    body.appendChild(el("div", "cog-rel-meta", metaBits.join(" · ")));
    row.appendChild(body);

    const side = el("div", "cog-rel-side");
    side.appendChild(el("div", "", "#" + rel.other_memory_id));
    side.appendChild(el("div", "", fmtTime(rel.created_at)));
    row.appendChild(side);

    if (rel.other_memory_id) {
      row.style.cursor = "pointer";
      row.addEventListener("click", () => selectMemory(rel.other_memory_id));
    }
    return row;
  }

  function renderRelations(panel, data) {
    const out = data.relations_out || [];
    const incoming = data.relations_in || [];
    panel.appendChild(sectionTitle(t("cognition.relationsTitle"), t("cognition.count", out.length + incoming.length)));

    panel.appendChild(el("div", "cog-note", t("cognition.relationsOut")));
    if (!out.length) {
      panel.appendChild(emptyState(t("cognition.noRelations")));
    } else {
      const box = el("div", "cog-relations");
      out.forEach((rel) => box.appendChild(relationRow(rel)));
      panel.appendChild(box);
    }

    panel.appendChild(el("div", "cog-note", t("cognition.relationsIn")));
    if (!incoming.length) {
      panel.appendChild(emptyState(t("cognition.noRelations")));
    } else {
      const box = el("div", "cog-relations");
      incoming.forEach((rel) => box.appendChild(relationRow(rel)));
      panel.appendChild(box);
    }
  }

  function beliefCard(belief) {
    const card = el("div", "cog-belief" + (Number(belief.confidence) < 0.5 ? " weak" : ""));
    card.appendChild(el("div", "cog-belief-text", belief.hypothesis || ""));

    const bar = el("div", "cog-belief-bar");
    const fill = el("span");
    const pct = Math.max(0, Math.min(100, Number(belief.confidence) * 100));
    fill.style.width = pct + "%";
    bar.appendChild(fill);
    card.appendChild(bar);

    const meta = el("div", "cog-belief-meta");
    meta.appendChild(el("span", "", t("cognition.confidence") + " " + fmtScore(belief.confidence)));
    if (belief.prediction_error !== undefined) {
      meta.appendChild(el("span", "", t("cognition.predictionError") + " " + fmtScore(belief.prediction_error)));
    }
    if (belief.evidence_memory_id) {
      meta.appendChild(el("span", "", "#" + belief.evidence_memory_id));
    }
    if (belief.updated_at) meta.appendChild(el("span", "", fmtTime(belief.updated_at)));
    card.appendChild(meta);
    return card;
  }

  function renderBeliefs(panel, data) {
    const beliefs = data.beliefs || [];
    const linked = beliefs.filter((b) => b.from_this_memory);
    const scope = beliefs.filter((b) => !b.from_this_memory);

    panel.appendChild(sectionTitle(t("cognition.beliefsTitle"), t("cognition.count", beliefs.length)));
    panel.appendChild(el("div", "cog-note", t("cognition.beliefsFromMemory")));
    if (!linked.length) {
      panel.appendChild(emptyState(t("cognition.noBeliefs")));
    } else {
      const box = el("div", "cog-atoms");
      linked.forEach((belief) => box.appendChild(beliefCard(belief)));
      panel.appendChild(box);
    }

    if (scope.length) {
      panel.appendChild(el("div", "cog-note", t("cognition.beliefsScope")));
      const box = el("div", "cog-atoms");
      scope.slice(0, 10).forEach((belief) => box.appendChild(beliefCard(belief)));
      panel.appendChild(box);
    }
  }

  async function loadList(reset = true) {
    const list = document.getElementById("cog-list");
    if (!list) return;
    if (reset) {
      STATE.page = 1;
      STATE.items = [];
      STATE.hasMore = false;
      STATE.total = 0;
      list.textContent = "";
      list.appendChild(el("div", "cog-empty", t("common.loading")));
    }
    STATE.loading = true;
    try {
      let data;
      if (STATE.relation) {
        data = await apiGet("cognition/memories", {
          relation: STATE.relation,
          page: STATE.page,
          page_size: 20,
          keyword: STATE.keyword || "",
        });
      } else {
        data = await apiGet("memories", {
          page: STATE.page,
          page_size: 20,
          keyword: STATE.keyword || "",
          sort: "created_desc",
        });
      }
      const items = (data && data.items) || [];
      STATE.total = Number(data && data.total) || STATE.items.length + items.length;
      STATE.items = reset ? items : STATE.items.concat(items);
      STATE.hasMore = Boolean(data && data.has_more);
      renderList();
      renderOverview();
    } catch (error) {
      if (reset) {
        list.textContent = "";
        list.appendChild(emptyState(t("cognition.loadFailed", error.message || error)));
      } else {
        renderList();
      }
    } finally {
      STATE.loading = false;
    }
  }

  async function loadOverview() {
    try {
      STATE.overview = await apiGet("cognition/relations", { limit: 50 });
    } catch (_error) {
      STATE.overview = null;
    }
    renderOverview();
  }

  async function selectMemory(memoryId) {
    STATE.selected = Number(memoryId);
    renderList();
    const panel = document.getElementById("cog-detail");
    panel.textContent = "";
    panel.appendChild(el("div", "cog-empty", t("common.loading")));
    try {
      const data = await apiGet("cognition/memory", { memory_id: STATE.selected });
      renderDetail(data);
    } catch (error) {
      panel.textContent = "";
      panel.appendChild(emptyState(t("cognition.loadFailed", error.message || error)));
    }
  }

  function bind() {
    const search = document.getElementById("cog-search");
    let timer = 0;
    search.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        STATE.keyword = search.value.trim();
        loadList(true);
      }, 300);
    });

    document.getElementById("cog-refresh").addEventListener("click", () => {
      loadOverview();
      loadList(true);
      if (STATE.selected) selectMemory(STATE.selected);
    });

    const nav = document.querySelector('.nav-item[data-page="cognition"]');
    if (nav) {
      nav.addEventListener("click", () => {
        if (STATE.ready) return;
        STATE.ready = true;
        loadOverview();
        loadList(true);
      });
    }
    window.addEventListener("languagechange", () => {
      if (!STATE.ready) return;
      renderList();
      renderOverview();
      if (STATE.selected) selectMemory(STATE.selected);
    });
  }

  function registerMessages() {
    if (typeof window.lmRegisterMessages === "function") {
      window.lmRegisterMessages(MESSAGES);
    }
  }

  function init() {
    bind();
    const panel = document.getElementById("cog-detail");
    if (panel) panel.appendChild(el("div", "cog-empty", t("cognition.selectHint")));
    const list = document.getElementById("cog-list");
    if (list) list.appendChild(el("div", "cog-empty", t("cognition.selectHint")));
  }

  // Register copy before the shell's first DOMContentLoaded pass translates
  // the page, otherwise freshly added keys would render as raw key names.
  registerMessages();

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
