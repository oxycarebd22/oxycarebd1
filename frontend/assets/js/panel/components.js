/* Component library (Wave 4.3): built on UI.h (textContent-only). */
const h = window.UI.h;
const t = (k, v) => window.t(k, v);

export { h };
export const tt = t;

export function badge(text, kind) {
  return h("span", { class: "badge" + (kind ? " badge-" + kind : ""), text: String(text) });
}

export function statusPill(status) {
  const map = { published: "success", paid: "success", verified: "success", active: "success",
                draft: "warning", pending: "warning", open: "info", resolved: "success",
                closed: "", suspended: "danger", rejected: "danger", expired: "danger" };
  return badge(status, map[status] || "");
}

export function field(labelText, input, errorText) {
  const wrap = h("div", { class: "field" },
    h("label", null, labelText));
  const id = input.getAttribute && input.getAttribute("id");
  if (id) wrap.querySelector("label").setAttribute("for", id);
  wrap.appendChild(input);
  if (errorText) {
    const err = h("div", { class: "field-error", text: errorText });
    if (id) err.id = id + "-error";
    wrap.appendChild(err);
  }
  return wrap;
}

export function textInput(attrs = {}) {
  return h("input", Object.assign({ class: "input", type: "text" }, attrs));
}
export function selectInput(options, attrs = {}) {
  const sel = h("select", Object.assign({ class: "input" }, attrs));
  (options || []).forEach((o) => {
    const opt = h("option", { value: o.value, text: o.label });
    if (o.selected) opt.selected = true;
    sel.appendChild(opt);
  });
  return sel;
}
export function button(text, opts = {}) {
  const attrs = { type: opts.type || "button", class: "btn" + (opts.kind ? " btn-" + opts.kind : "") + (opts.size === "sm" ? " btn-sm" : ""), text };
  if (opts.id) attrs.id = opts.id;
  if (opts.disabled) attrs.disabled = "disabled";
  const b = h("button", attrs);
  if (opts.onClick) b.addEventListener("click", opts.onClick);
  return b;
}
export function iconButton(label, opts = {}) {
  const b = h("button", { type: "button", class: "btn btn-ghost btn-sm icon-btn", "aria-label": label, title: label, text: opts.icon || label });
  if (opts.id) b.id = opts.id;
  if (opts.onClick) b.addEventListener("click", opts.onClick);
  return b;
}

export function pageHeader(titleKey, actions) {
  const right = h("span", { class: "spacer" });
  const wrap = h("div", { class: "page-head" }, h("h1", { id: "view-heading", tabindex: "-1", text: t(titleKey) }), right);
  if (actions) wrap.appendChild(actions);
  return wrap;
}

export function kpiCard(labelKey, value, opts = {}) {
  const card = h("article", { class: "card kpi" }, h("h3", { text: t(labelKey) }),
    h("p", { class: "big" }, h("span", { text: String(value) })));
  if (opts.deltaPct != null) {
    const up = opts.deltaPct >= 0;
    card.appendChild(h("p", { class: up ? "delta-up" : "delta-down" },
      (up ? "▲ " : "▼ ") + Math.abs(opts.deltaPct) + "%"));
  }
  if (opts.hint) card.appendChild(h("p", { class: "muted" }, h("small", { text: opts.hint })));
  if (opts.definitionKey) card.title = t(opts.definitionKey);
  if (opts.spark) card.appendChild(opts.spark);
  return card;
}

export function emptyState(titleKey, textKey) {
  return h("div", { class: "empty" }, h("h3", { text: t(titleKey) }), h("p", { text: t(textKey) }));
}

export function meterBar(used, limit) {
  const pctv = limit > 0 ? Math.max(0, Math.min(100, Math.round((used / limit) * 100))) : 0;
  const bucket = Math.round(pctv / 10) * 10;
  return h("div", { class: "meter", role: "progressbar", "aria-valuenow": pctv, "aria-valuemin": 0, "aria-valuemax": 100 },
    h("i", { class: "meter-w" + bucket }));
}

/* Modal with focus trap, Escape, return focus. */
export function openModal({ title, body, actions }) {
  const lastFocus = document.activeElement;
  const titleEl = h("h2", { id: "modal-title-x", text: title || "" });
  const content = h("div", { class: "modal" }, titleEl);
  if (typeof body === "string") content.appendChild(h("p", { text: body }));
  else if (body) content.appendChild(body);
  const backdrop = h("div", { class: "modal-backdrop open" }, content);
  const box = h("div", { class: "modal-actions" });
  let closed = false;
  function close(result) {
    if (closed) return;
    closed = true;
    backdrop.remove();
    document.removeEventListener("keydown", onKey, true);
    if (lastFocus && lastFocus.focus) lastFocus.focus();
    if (resolveFn) resolveFn(result);
  }
  let resolveFn = null;
  const promise = new Promise((res) => { resolveFn = res; });
  (actions || [{ label: t("common.ok") || "OK", value: true }]).forEach((a) => {
    const b = button(a.label, { kind: a.kind || "", onClick: () => { if (a.onClick) a.onClick(close); else close(a.value); } });
    box.appendChild(b);
  });
  content.appendChild(box);
  backdrop.setAttribute("role", "dialog");
  backdrop.setAttribute("aria-modal", "true");
  backdrop.setAttribute("aria-labelledby", "modal-title-x");
  backdrop.addEventListener("click", (e) => { if (e.target === backdrop) close(false); });
  function onKey(e) {
    if (e.key === "Escape") { e.preventDefault(); close(false); }
    if (e.key === "Tab") {
      const f = content.querySelectorAll("button, input, select, textarea, a[href], [tabindex]");
      const list = Array.from(f).filter((x) => !x.disabled && x.offsetParent !== null);
      if (!list.length) return;
      const idx = list.indexOf(document.activeElement);
      e.preventDefault();
      const next = list[(idx + (e.shiftKey ? -1 : 1) + list.length) % list.length];
      next.focus();
    }
  }
  document.addEventListener("keydown", onKey, true);
  document.body.appendChild(backdrop);
  const first = content.querySelector("input, select, textarea, button");
  if (first) first.focus();
  promise.close = close;
  return promise;
}

export async function promptModal(title, labelText, opts = {}) {
  const input = textInput({ id: "modal-prompt-input", type: opts.type || "text" });
  const body = field(labelText, input);
  const p = openModal({
    title, body,
    actions: [
      { label: t("common.cancel"), value: false },
      { label: opts.okLabel || t("common.confirm"), value: true, kind: "danger" },
    ],
  });
  const result = await p;
  return result ? input.value : null;
}

export function toast(message, type, undo) {
  const box = document.getElementById("toasts") || document.body.appendChild(h("div", { id: "toasts", "aria-live": "polite" }));
  const el = h("div", { class: "toast" + (type ? " toast-" + type : "") }, h("span", { text: String(message) }));
  if (undo) {
    const ub = button(undo.label, { kind: "ghost", size: "sm", onClick: () => { undo.fn(); el.remove(); } });
    el.appendChild(document.createTextNode(" "));
    el.appendChild(ub);
    setTimeout(() => el.remove(), 8000);
  } else {
    setTimeout(() => el.remove(), 4200);
  }
  if (type === "error") el.setAttribute("role", "alert");
  box.appendChild(el);
  return el;
}

export const confirmDialog = (message, confirmLabel) =>
  window.UI.confirm(message, confirmLabel);

/* DataTable: sortable, paginated via envelope, selectable rows, states. */
export function createDataTable(container, opts) {
  const state = { page: 1, pageSize: opts.pageSize || 20, sort: opts.initialSort || "id", order: "desc", selected: new Set() };
  const head = h("div", { class: "tblwrap" });
  const table = h("table", { class: "tbl" });
  const thead = h("thead", null, h("tr", null));
  const tbody = h("tbody", null);
  table.append(thead, tbody);
  head.appendChild(table);
  const foot = h("div", { class: "u-flex-gap10 u-mt8" });
  const bulkBar = h("div", { class: "bulk-bar" });
  container.replaceChildren(bulkBar, head, foot);

  function renderHead() {
    thead.replaceChildren();
    const tr = h("tr", null);
    if (opts.selectable) {
      const th = h("th", null);
      const cb = h("input", { type: "checkbox", "aria-label": t("common.select_all") || "Select all" });
      cb.addEventListener("change", () => {
        state.rows.forEach((r) => { if (cb.checked) state.selected.add(r.id); else state.selected.delete(r.id); });
        renderBody();
        renderBulk();
      });
      th.appendChild(cb);
      tr.appendChild(th);
    }
    (opts.columns || []).forEach((col) => {
      const th = h("th", null);
      if (col.sortable !== false && col.key) {
        const arrow = state.sort === col.key ? (state.order === "asc" ? " ▲" : " ▼") : "";
        const b = button(t(col.label) + arrow, { kind: "ghost", size: "sm", onClick: () => {
          if (state.sort === col.key) state.order = state.order === "asc" ? "desc" : "asc";
          else { state.sort = col.key; state.order = "asc"; }
          load();
        } });
        th.appendChild(b);
      } else {
        th.textContent = t(col.label);
      }
      tr.appendChild(th);
    });
    if (opts.rowActions) tr.appendChild(h("th", { text: t("common.actions") || "Actions" }));
    thead.appendChild(tr);
  }

  function renderBulk() {
    bulkBar.replaceChildren();
    if (opts.selectable && state.selected.size) {
      bulkBar.appendChild(h("span", { text: state.selected.size + " " + (t("common.selected") || "selected") }));
      (opts.bulkActions || []).forEach((a) => {
        bulkBar.appendChild(button(a.label, { size: "sm", kind: a.kind || "", onClick: () => a.fn([...state.selected], reload) }));
      });
    }
  }

  function renderBody() {
    tbody.replaceChildren();
    (state.rows || []).forEach((row) => {
      const tr = h("tr", null);
      if (opts.selectable) {
        const td = h("td", null);
        const cb = h("input", { type: "checkbox", "aria-label": t("common.select_row") || "Select row" });
        if (state.selected.has(row.id)) cb.checked = true;
        cb.addEventListener("change", () => { if (cb.checked) state.selected.add(row.id); else state.selected.delete(row.id); renderBulk(); });
        td.appendChild(cb);
        tr.appendChild(td);
      }
      (opts.columns || []).forEach((col) => {
        const td = h("td", null);
        if (col.render) td.appendChild(col.render(row));
        else td.textContent = row[col.key] != null ? String(row[col.key]) : "";
        tr.appendChild(td);
      });
      if (opts.rowActions) {
        const td = h("td", null);
        const wrap = h("div", { class: "u-flex-gap8" });
        opts.rowActions(row).forEach((a) => {
          wrap.appendChild(a);
        });
        td.appendChild(wrap);
        tr.appendChild(td);
      }
      if (opts.onRow) tr.addEventListener("click", () => opts.onRow(row));
      tbody.appendChild(tr);
    });
  }

  async function load() {
    renderHead();
    tbody.replaceChildren(h("tr", null, h("td", { colspan: 99 }, h("span", { class: "muted", text: t("common.loading") }))));
    try {
      const data = await opts.load({ page: state.page, pageSize: state.pageSize, sort: state.sort, order: state.order, q: state.q || "" });
      const items = Array.isArray(data) ? data : data.items || [];
      state.rows = items;
      state.total = Array.isArray(data) ? data.length : (data.total ?? data.length ?? items.length);
      state.selected.clear();
      if (!items.length) {
        tbody.replaceChildren(h("tr", null, h("td", { colspan: 99 }, emptyState(opts.emptyTitle || "common.empty_title", opts.emptyText || "common.empty_text"))));
      } else renderBody();
      renderBulk();
      renderFoot();
    } catch (err) {
      tbody.replaceChildren(h("tr", null, h("td", { colspan: 99 },
        h("div", null, h("p", { text: err.message }), button(t("common.retry") || "Retry", { size: "sm", onClick: load })))));
    }
  }

  function renderFoot() {
    foot.replaceChildren();
    const pages = Math.max(1, Math.ceil((state.total || 0) / state.pageSize));
    foot.appendChild(button(t("common.prev") || "Prev", { kind: "ghost", size: "sm", disabled: state.page <= 1, onClick: () => { state.page -= 1; load(); } }));
    foot.appendChild(h("span", { text: state.page + " / " + pages + " · " + (state.total || 0) }));
    foot.appendChild(button(t("common.next") || "Next", { kind: "ghost", size: "sm", disabled: state.page >= pages, onClick: () => { state.page += 1; load(); } }));
  }

  function reload() { state.page = 1; load(); }
  load();
  return { reload, setQuery(q) { state.q = q; reload(); }, getSelected: () => [...state.selected] };
}
