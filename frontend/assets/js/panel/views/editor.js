import { api } from "../api.js";
import { store } from "../store.js";
import { h, tt as t, field, textInput, selectInput, button, pageHeader, statusPill, confirmDialog, toast, badge, emptyState } from "../components.js";
import { lineChart, barChart } from "../charts.js";
import { navigate } from "../router.js";
import { createSectionsPanel } from "./sections.js";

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

function templatePoster(templateId, label) {
  const thumb = h("img", {
    class: "preview-frame tpl-thumb tpl-thumb-poster",
    src: window.UI.assetUrl("assets/img/templates/" + templateId + "-desktop.webp"),
    alt: label,
    role: "button",
    tabindex: "0",
    "aria-label": `${t("editor.preview")}: ${label}`,
    loading: "lazy",
    decoding: "async",
  });
  const openPreview = () => {
    const preview = h("iframe", {
      class: "preview-frame tpl-thumb",
      src: "/templates/" + templateId + "/preview",
      title: label,
      loading: "lazy",
      sandbox: "allow-same-origin",
      tabindex: "0",
    });
    thumb.replaceWith(preview);
    preview.focus();
  };
  thumb.addEventListener("click", openPreview);
  thumb.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      openPreview();
    }
  });
  return thumb;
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
  const myRole = site.my_role || (store.me && site.owner_id === store.me.id ? "owner" : "viewer");
  let contentState = (site.draft && site.draft.content && typeof site.draft.content === "object")
    ? site.draft.content : (site.content || null);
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
  const logoDraftId = draft.logo_image_id != null ? draft.logo_image_id : site.logo_image_id;
  const logoI = selectInput([{ value: "", label: t("editor.no_logo"), selected: !logoDraftId }]
    .concat(mediaList.map((m) => ({ value: String(m.id), label: m.original_name, selected: String(m.id) === String(logoDraftId) }))));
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

  const saveIndicator = h("span", { class: "muted", id: "save-indicator", "aria-live": "polite", text: site.has_unpublished_changes ? t("editor.unpublished_changes") : "" });
  const publishBtn = button(t("editor.publish_changes"), { onClick: publish, onClickCapture: true });
  if (site.has_unpublished_changes) publishBtn.appendChild(document.createTextNode(" •"));
  const liveLink = h("a", { class: "btn btn-ghost btn-sm", id: "view-live-link", target: "_blank", rel: "noopener", text: t("editor.view_live"), hidden: "" });
  if (site.status === "published" && site.url) { liveLink.href = site.url; liveLink.hidden = false; }

  let previewTimer = null, saveTimer = null, dirty = false;
  function values() {
    return {
      title: titleI.value, hero_text: heroI.value, template: tplI.value,
      color: colorText.value || colorI.value,
      hero_image_id: imgI.value ? Number(imgI.value) : null,
      logo_image_id: logoI.value ? Number(logoI.value) : null,
      source_lang: langI.value,
      ...(contentState ? { content: contentState } : {}),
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
      if (r && r.url) { liveLink.href = r.url; liveLink.hidden = false; }
      doPreview();
    } catch (e) { showErr(e); }
  }

  [titleI, heroI, tplI, imgI, logoI, langI].forEach((el) => {
    el.addEventListener("input", () => { schedulePreview(); scheduleSave(); });
    el.addEventListener("change", () => { schedulePreview(); scheduleSave(); });
  });
  // M7 role gating (server enforces too): viewer read-only, content cannot restyle.
  if (myRole === "viewer") {
    [titleI, heroI, tplI, colorI, colorText, imgI, logoI, langI].forEach((el) => { el.disabled = true; });
    publishBtn.style.display = "none";
  } else if (myRole === "content") {
    tplI.disabled = true; colorI.disabled = true; colorText.disabled = true;
  }

  window.addEventListener("beforeunload", (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { e.preventDefault(); doSave(true); }
  });

  const form = h("form", { id: "editor-form-real", novalidate: "" },
    field(t("editor.title"), titleI),
    field("hero_text", heroI),
    field(t("editor.templates_gallery"), tplI),
    field(t("editor.hero_image"), imgI),
    field(t("editor.site_logo"), logoI),
    field(t("settings.language"), langI),
    field("Color", colorI),
    field("Color (hex)", colorText),
    contrastNote,
    h("div", { class: "u-flex-gap8" }, publishBtn, button(t("common.save") || "Save draft", { kind: "ghost", onClick: () => doSave(true) }), saveIndicator, liveLink));
  form.addEventListener("submit", (e) => e.preventDefault());

  const tplGallery = h("div", { class: "tpl-gallery" });
  TEMPLATES.forEach((tpl) => {
    const label = t("templates." + tpl + "_name");
    const thumb = templatePoster(tpl, label);
    const card = h("figure", { class: "card tpl-card-" + tpl },
      thumb,
      h("figcaption", { class: "u-flex-gap8" }, h("span", { text: label }),
        button(t("common.select") || "Select", { size: "sm", onClick: () => { tplI.value = tpl; schedulePreview(); scheduleSave(); } })));
    tplGallery.appendChild(card);
  });
  // Variant presets (2nd style per category): applies theme + section arrangement.
  [["business-clinic", "business"], ["portfolio-bold", "portfolio"], ["shop-fashion", "shop"], ["landing-waitlist", "landing"]].forEach(([pid, cat]) => {
    const key = pid.replace(/-/g, "_");
    const label = t("templates." + key + "_name");
    const thumb = templatePoster(pid, label);
    const card = h("figure", { class: "card tpl-card-" + cat },
      thumb,
      h("figcaption", { class: "u-flex-gap8" }, h("span", { text: label }),
        button(t("editor.apply_variant"), { size: "sm", kind: "subtle", onClick: async () => {
          tplI.value = cat;
          try {
            const r = await api.post(`/api/sites/${sid}/content/initialize`, { preset: pid });
            contentState = (r.draft && r.draft.content) || null;
            schedulePreview(); scheduleSave();
            toast(t("editor.saved"), "success");
          } catch (e) { showErr(e); }
        } })));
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

  const sectionsPane = h("div", { hidden: "" });
  sectionsPane.appendChild(createSectionsPanel({
    siteId: sid, mediaList,
    initialContent: contentState,
    aiEnabled: !!site.ai_enabled,
    onChange: (content) => { contentState = content; schedulePreview(); scheduleSave(); },
    onError: showErr,
  }));

  const membersHost = h("div", null);
  settingsPane.appendChild(membersHost);
  const domainsHost = h("div", null);
  settingsPane.appendChild(domainsHost);

  async function loadDomains() {
    try {
      const rows = await api.get(`/api/sites/${sid}/domains`);
      domainsHost.replaceChildren(h("h3", { text: t("domains.title") }),
        h("p", { class: "muted", text: t("domains.help") }));
      rows.forEach((d) => {
        const row = h("div", { class: "u-flex-gap8 card-gap" },
          h("span", { text: d.domain }),
          badge(t("domains.status_" + d.status), d.status === "active" ? "success" : d.status === "failed" ? "danger" : "warning"));
        if (d.status !== "active") {
          row.appendChild(h("code", { class: "muted", text: d.verify_host + " TXT " + d.token }));
        }
        if (myRole === "owner") {
          row.appendChild(button(t("domains.verify"), { size: "sm", kind: "subtle", onClick: async () => {
            try { await api.post(`/api/sites/${sid}/domains/${d.id}/verify`, {}); loadDomains(); } catch (e) { showErr(e); }
          } }));
          row.appendChild(button(t("domains.delete"), { size: "sm", kind: "danger", onClick: async () => {
            if (!(await confirmDialog(t("domains.delete") + " — " + d.domain + "?"))) return;
            try { await api.del(`/api/sites/${sid}/domains/${d.id}`); loadDomains(); } catch (e) { showErr(e); }
          } }));
        }
        domainsHost.appendChild(row);
      });
      if (myRole === "owner") {
        const domI = textInput({ placeholder: "example.com" });
        domainsHost.appendChild(h("div", { class: "u-flex-gap8" }, domI,
          button(t("domains.add"), { size: "sm", onClick: async () => {
            try { await api.post(`/api/sites/${sid}/domains`, { domain: domI.value.trim() }); loadDomains(); }
            catch (e) { showErr(e); }
          } })));
      }
    } catch (e) { domainsHost.replaceChildren(); }
  }

  async function loadMembers() {
    try {
      const rows = await api.get(`/api/sites/${sid}/members`);
      membersHost.replaceChildren(h("h3", { text: t("members.title") }));
      rows.forEach((m) => {
        const roleSel = selectInput(["editor", "content", "viewer"].map((r) => ({
          value: r, label: t("members.role_" + r), selected: m.role === r,
        })));
        if (myRole !== "owner") roleSel.disabled = true;
        roleSel.addEventListener("change", async () => {
          try { await api.put(`/api/sites/${sid}/members/${m.id}`, { role: roleSel.value }); toast(t("editor.saved"), "success"); }
          catch (e) { showErr(e); }
        });
        const row = h("div", { class: "u-flex-gap8 card-gap" },
          h("span", { text: m.email }),
          badge(t("members.status_" + m.status), m.status === "active" ? "success" : "warning"),
          roleSel);
        if (myRole === "owner") {
          row.appendChild(button(t("members.remove"), { size: "sm", kind: "danger", onClick: async () => {
            if (!(await confirmDialog(t("members.remove") + " — " + m.email + "?"))) return;
            try { await api.del(`/api/sites/${sid}/members/${m.id}`); loadMembers(); } catch (e) { showErr(e); }
          } }));
        }
        membersHost.appendChild(row);
      });
      if (myRole === "owner") {
        const emailI = textInput({ placeholder: t("members.email"), type: "email" });
        const roleI = selectInput(["editor", "content", "viewer"].map((r) => ({
          value: r, label: t("members.role_" + r),
        })));
        membersHost.appendChild(h("div", { class: "u-flex-gap8" }, emailI, roleI,
          button(t("members.invite"), { size: "sm", onClick: async () => {
            try {
              await api.post(`/api/sites/${sid}/members`, { email: emailI.value.trim(), role: roleI.value });
              toast(t("members.invite_sent"), "success");
              loadMembers();
            } catch (e) { showErr(e); }
          } })));
      }
    } catch (e) { membersHost.replaceChildren(); }
  }

  const tabs = h("div", {
    class: "tabs",
    role: "tablist",
    "aria-label": t("editor.title"),
    "aria-orientation": "horizontal",
  });
  const panes = { editor: editorPane, sections: sectionsPane, analytics: analyticsPane, versions: versionsPane, settings: settingsPane };
  const tabKeys = Object.keys(panes);
  const tabButtons = {};
  tabKeys.forEach((key) => {
    const pane = panes[key];
    pane.id = `editor-pane-${key}`;
    pane.setAttribute("role", "tabpanel");
    pane.setAttribute("aria-labelledby", `editor-tab-${key}`);
    const b = button(t("editor.tab_" + key), { kind: key === "editor" ? "" : "ghost", size: "sm" });
    b.id = `editor-tab-${key}`;
    b.setAttribute("role", "tab");
    b.setAttribute("aria-controls", pane.id);
    b.setAttribute("aria-selected", key === "editor" ? "true" : "false");
    b.setAttribute("tabindex", key === "editor" ? "0" : "-1");
    tabButtons[key] = b;
    b.addEventListener("click", () => activateTab(key));
    b.addEventListener("keydown", (e) => {
      let nextIndex = tabKeys.indexOf(key);
      if (e.key === "ArrowRight") nextIndex = (nextIndex + 1) % tabKeys.length;
      else if (e.key === "ArrowLeft") nextIndex = (nextIndex - 1 + tabKeys.length) % tabKeys.length;
      else if (e.key === "Home") nextIndex = 0;
      else if (e.key === "End") nextIndex = tabKeys.length - 1;
      else return;
      e.preventDefault();
      activateTab(tabKeys[nextIndex], true);
    });
    if (key === "editor") b.classList.add("active");
    tabs.appendChild(b);
  });

  function activateTab(key, moveFocus = false) {
    tabKeys.forEach((tabKey) => {
      const active = tabKey === key;
      if (active) panes[tabKey].removeAttribute("hidden");
      else panes[tabKey].setAttribute("hidden", "");
      tabButtons[tabKey].classList.toggle("active", active);
      tabButtons[tabKey].setAttribute("aria-selected", String(active));
      tabButtons[tabKey].setAttribute("tabindex", active ? "0" : "-1");
    });
    if (moveFocus) tabButtons[key].focus();
    if (key === "analytics") loadAnalytics();
    if (key === "versions") loadVersions();
    if (key === "settings") { loadMembers(); loadDomains(); }
  }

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
      if (!rows.length) versionsPane.appendChild(emptyState("editor.versions_empty", "editor.versions_empty_text"));
    } catch (e) { showErr(e); }
  }

  wrap.append(errBox, myRole === "viewer" ? h("div", { class: "alert alert-warning", text: t("members.read_only") }) : h("span", null), h("div", { class: "u-flex-gap8" }, statusPill(site.status),
    site.has_unpublished_changes ? badge(t("editor.unpublished_changes"), "warning") : h("span", null)), tabs, editorPane, sectionsPane, analyticsPane, versionsPane, settingsPane);
  root.appendChild(wrap);
  await doPreview();
}
