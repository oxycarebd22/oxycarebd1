import { api } from "../api.js";
import { store } from "../store.js";
import { h, tt as t, field, textInput, selectInput, button, pageHeader, statusPill, confirmDialog, toast, badge } from "../components.js";
import { lineChart, barChart } from "../charts.js";
import { navigate } from "../router.js";

const TEMPLATES = ["business", "portfolio", "shop", "landing"];

function luminance(hex) {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex || "");
  if (!m) return 1;
  const n = parseInt(m[1], 16);
  const chans = [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255]
    .map((c) => (c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4)));
  return 0.2126 * chans[0] + 0.7152 * chans[1] + 0.0722 * chans[2];
}
function contrastOnWhite(hex) {
  return 1.05 / (luminance(hex) + 0.05);
}

export async function editor(root, params) {
  const sid = params.id;
  const sites = await api.get("/api/sites").catch(() => []);
  let site = (sites || []).find((s) => String(s.id) === String(sid));
  if (!site) {
    try {
      const exp = await api.get("/api/me/export");
      site = (exp.sites || []).find((s) => String(s.id) === String(sid));
    } catch (e) { /* fallthrough */ }
  }
  if (!site) {
    root.appendChild(h("div", { class: "alert alert-error", text: t("errors.site_not_found") }));
    return;
  }
  const draft = site.draft && typeof site.draft === "object" && Object.keys(site.draft).length ? site.draft : site;
  const mediaRes = await api.get("/api/media").catch(() => []);
  const mediaList = Array.isArray(mediaRes) ? mediaRes : mediaRes.items || [];

  const wrap = h("div", null);
  wrap.appendChild(pageHeader("editor.title"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };

  const titleI = textInput({ id: "ed-title", value: draft.title || site.title || "" });
  const heroI = textInput({ id: "ed-hero", value: draft.hero_text || site.hero_text || "" });
  const nameI = textInput({ id: "ed-name", value: site.name || "" });
  const tplI = selectInput(TEMPLATES.map((x) => ({ value: x, label: t("templates." + x + "_name"), selected: x === (draft.template || site.template) })));
  const colorI = textInput({ id: "ed-color", type: "color", value: draft.color || site.color || "#2563eb" });
  const colorText = textInput({ id: "ed-color-text", value: draft.color || site.color || "" });
  const imgI = selectInput([{ value: "", label: t("editor.no_hero_image"), selected: !draft.hero_image_id }]
    .concat(mediaList.map((m) => ({ value: String(m.id), label: m.original_name, selected: String(m.id) === String(draft.hero_image_id) }))));
  const langI = selectInput([
    { value: "en", label: "English", selected: (draft.source_lang || site.source_lang) === "en" },
    { value: "bn-mix", label: "বাংলা (Banglish)", selected: (draft.source_lang || site.source_lang) === "bn-mix" },
  ]);
  const contrastNote = h("p", { class: "muted", "aria-live": "polite" });
  function checkContrast() {
    const ratio = contrastOnWhite(colorI.value || colorText.value);
    contrastNote.textContent = ratio < 4.5 ? t("editor.contrast_warning") : t("editor.contrast_ok");
    contrastNote.className = ratio < 4.5 ? "alert alert-warning" : "muted";
  }
  colorI.addEventListener("input", () => { colorText.value = colorI.value; checkContrast(); schedulePreview(); scheduleSave(); });
  colorText.addEventListener("input", () => { if (/^#[0-9a-fA-F]{6}$/.test(colorText.value)) colorI.value = colorText.value; checkContrast(); schedulePreview(); scheduleSave(); });
  checkContrast();

  const iframe = h("iframe", { class: "preview-frame", title: t("editor.preview"), sandbox: "allow-same-origin" });
  iframe.setAttribute("loading", "lazy");
  const deviceRow = h("div", { class: "u-flex-gap8" });
  const pvWrap = h("div", { class: "preview-wide" }, iframe);
  const devBtns = [];
  [["mobile", "preview-mobile"], ["tablet", "preview-tablet"], ["desktop", "preview-wide"]].forEach(([label, cls]) => {
    const b = button(t("editor." + label), { size: "sm", kind: "subtle", onClick: () => {
      pvWrap.className = cls;
      devBtns.forEach((x) => {
        const on = x === b;
        x.classList.toggle("is-active", on);
        x.setAttribute("aria-pressed", on ? "true" : "false");
      });
    } });
    if (label === "desktop") { b.classList.add("is-active"); b.setAttribute("aria-pressed", "true"); }
    else b.setAttribute("aria-pressed", "false");
    devBtns.push(b);
    deviceRow.appendChild(b);
  });

  const saveIndicator = h("span", { class: "muted", "aria-live": "polite", text: site.has_unpublished_changes ? t("editor.unpublished_changes") : "" });
  const publishBtn = button(t("editor.publish_changes"), { onClick: publish, onClickCapture: true });
  if (site.has_unpublished_changes) publishBtn.appendChild(document.createTextNode(" •"));

  let previewTimer = null, saveTimer = null, dirty = false;
  function values() {
    return {
      title: titleI.value, hero_text: heroI.value, template: tplI.value,
      color: colorText.value || colorI.value,
      hero_image_id: imgI.value ? Number(imgI.value) : null,
      source_lang: langI.value,
    };
  }
  async function doPreview() {
    try {
      const r = await api.post(`/api/sites/${sid}/preview`, values());
      if (r.preview_url) iframe.src = r.preview_url;
    } catch (e) { /* preview is best-effort */ }
  }
  function schedulePreview() { dirty = true; clearTimeout(previewTimer); previewTimer = setTimeout(doPreview, 400); }
  async function doSave(showMsg) {
    try {
      saveIndicator.textContent = t("editor.saving");
      const r = await api.put(`/api/sites/${sid}/draft`, values());
      saveIndicator.textContent = t("editor.saved");
      dirty = false;
      site.has_unpublished_changes = r.has_unpublished_changes;
      return r;
    } catch (e) { showErr(e); return null; }
  }
  function scheduleSave() { clearTimeout(saveTimer); saveTimer = setTimeout(() => doSave(false), 800); }

  async function publish() {
    try {
      await doSave(false);
      const r = await api.post(`/api/sites/${sid}/publish`, {});
      toast(t("notifications.site_published"), "success");
      saveIndicator.textContent = "";
      site = r;
      doPreview();
    } catch (e) { showErr(e); }
  }

  [titleI, heroI, tplI, imgI, langI].forEach((el) => {
    el.addEventListener("input", () => { schedulePreview(); scheduleSave(); });
    el.addEventListener("change", () => { schedulePreview(); scheduleSave(); });
  });

  window.addEventListener("beforeunload", (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { e.preventDefault(); doSave(true); }
  });

  const form = h("form", { id: "editor-form-real", novalidate: "" },
    field(t("editor.title"), titleI),
    field("hero_text", heroI),
    field(t("editor.templates_gallery"), tplI),
    field(t("editor.hero_image"), imgI),
    field(t("settings.language"), langI),
    field("Color", colorI),
    field("Color (hex)", colorText),
    contrastNote,
    h("div", { class: "u-flex-gap8" }, publishBtn, button(t("common.save") || "Save draft", { kind: "ghost", onClick: () => doSave(true) }), saveIndicator));
  form.addEventListener("submit", (e) => e.preventDefault());

  const tplGallery = h("div", { class: "tpl-gallery" });
  TEMPLATES.forEach((tpl) => {
    const card = h("figure", { class: "card tpl-card-" + tpl },
      h("iframe", { class: "preview-frame tpl-thumb", src: "/templates/" + tpl + "/preview", title: tpl, loading: "lazy", sandbox: "allow-same-origin" }),
      h("figcaption", { class: "u-flex-gap8" }, h("span", { text: t("templates." + tpl + "_name") }),
        button(t("common.select") || "Select", { size: "sm", onClick: () => { tplI.value = tpl; schedulePreview(); scheduleSave(); } })));
    tplGallery.appendChild(card);
  });

  const editorPane = h("div", { class: "editor-split" },
    h("section", null, form, h("h3", { text: t("editor.templates_gallery") }), tplGallery),
    h("section", null, h("h3", { text: t("editor.preview") }), deviceRow, pvWrap));

  const analyticsPane = h("div", { hidden: "" }, h("p", { class: "muted", text: t("charts.visitors") }));
  const versionsPane = h("div", { hidden: "" });
  const settingsPane = h("div", { hidden: "" },
    field(t("editor.rename"), nameI),
    h("div", { class: "u-flex-gap8" },
      button(t("common.save") || "Save", { onClick: async () => {
        try { await api.put(`/api/sites/${sid}`, { name: nameI.value }); toast(t("editor.saved"), "success"); } catch (e) { showErr(e); }
      } }),
      button(t("editor.delete_site"), { kind: "danger", onClick: async () => {
        if (!(await confirmDialog(t("editor.delete_site") + "?"))) return;
        try { await api.del(`/api/sites/${sid}`); navigate("#/sites"); } catch (e) { showErr(e); }
      } }),
      site.deleted_at ? button(t("editor.restore_site"), { kind: "subtle", onClick: async () => {
        try { await api.post(`/api/sites/${sid}/restore`, {}); toast(t("editor.saved"), "success"); } catch (e) { showErr(e); }
      } }) : h("span", null)));

  const tabs = h("div", { class: "tabs", role: "tablist" });
  const panes = { editor: editorPane, analytics: analyticsPane, versions: versionsPane, settings: settingsPane };
  Object.keys(panes).forEach((key) => {
    const b = button(t("editor.tab_" + key), { kind: key === "editor" ? "" : "ghost", size: "sm" });
    b.setAttribute("role", "tab");
    b.addEventListener("click", async () => {
      Object.values(panes).forEach((p) => p.setAttribute("hidden", ""));
      panes[key].removeAttribute("hidden");
      tabs.querySelectorAll("button").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      if (key === "analytics") await loadAnalytics();
      if (key === "versions") await loadVersions();
    });
    if (key === "editor") b.classList.add("active");
    tabs.appendChild(b);
  });

  async function loadAnalytics() {
    analyticsPane.replaceChildren(h("p", { class: "muted", text: t("common.loading") }));
    try {
      const st = await api.get(`/api/sites/${sid}/stats?range=30d`);
      analyticsPane.replaceChildren();
      const host = h("div", null);
      lineChart(host, [
        { name: "views", values: (st.series || []).map((r) => r.views) },
        { name: "uniques", values: (st.series || []).map((r) => r.uniques) },
      ], { labels: (st.series || []).map((r) => r.day), label: t("charts.views") });
      analyticsPane.appendChild(host);
      const bars = h("div", null);
      barChart(bars, Object.entries(st.referrers || {}).map(([label, value]) => ({ label, value })), { label: t("charts.visitors") });
      analyticsPane.appendChild(bars);
      analyticsPane.appendChild(h("p", null,
        h("strong", { text: t("charts.views") + ": " + st.totals.views + " · " }),
        h("strong", { text: t("charts.uniques") + ": " + st.totals.uniques + " · " }),
        h("strong", { text: t("charts.bots") + ": " + st.totals.bots })));
    } catch (e) { analyticsPane.replaceChildren(h("p", { class: "alert alert-error", text: e.message })); }
  }

  async function loadVersions() {
    versionsPane.replaceChildren(h("p", { class: "muted", text: t("editor.versions_hint") }));
    try {
      const rows = await api.get(`/api/sites/${sid}/versions`);
      rows.forEach((v) => {
        versionsPane.appendChild(h("div", { class: "card card-gap u-flex-gap10" },
          badge("v" + v.version),
          h("span", { text: (v.snapshot && v.snapshot.title) || "" }),
          h("span", { class: "muted", text: v.created_at ? window.I18N.formatDate(v.created_at) : "" }),
          button(t("editor.rollback"), { size: "sm", onClick: async () => {
            try { await api.post(`/api/sites/${sid}/rollback/${v.version}`, {}); toast(t("editor.draft_restored"), "success"); doPreview(); }
            catch (e) { showErr(e); }
          } })));
      });
      if (!rows.length) versionsPane.appendChild(h("p", { class: "muted", text: t("common.empty_text") }));
    } catch (e) { showErr(e); }
  }

  wrap.append(errBox, h("div", { class: "u-flex-gap8" }, statusPill(site.status),
    site.has_unpublished_changes ? badge(t("editor.unpublished_changes"), "warning") : h("span", null)), tabs, editorPane, analyticsPane, versionsPane, settingsPane);
  root.appendChild(wrap);
  await doPreview();
}
