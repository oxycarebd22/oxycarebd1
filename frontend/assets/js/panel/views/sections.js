/* M1 sections editor: theme + pages + section list + per-type prop forms.
   Talks to the same draft autosave as the classic editor fields: every
   mutation calls onChange(content) and the host editor debounces save+preview. */
import { api } from "../api.js";
import { h, tt as t, field, textInput, selectInput, button, confirmDialog, toast } from "../components.js";

const TYPES = ["hero", "text", "cards", "chips", "gallery", "cta", "contact", "shop_grid", "appointment", "waitlist"];

const SCHEMA = {
  hero: [
    { key: "title", kind: "text", cap: 200 },
    { key: "text", kind: "textarea", cap: 400 },
    { key: "image_id", kind: "media" },
    { key: "align", kind: "align" },
    { key: "cta_label", kind: "text", cap: 60 },
    { key: "cta_href", kind: "text", cap: 300 },
  ],
  text: [
    { key: "heading", kind: "text", cap: 200 },
    { key: "body", kind: "textarea", cap: 5000 },
  ],
  cards: [
    { key: "heading", kind: "text", cap: 200 },
    { key: "items", kind: "items", item: { title: "text", text: "textarea" }, max: 6 },
  ],
  chips: [
    { key: "heading", kind: "text", cap: 200 },
    { key: "items", kind: "strings", max: 8 },
  ],
  gallery: [
    { key: "heading", kind: "text", cap: 200 },
    { key: "items", kind: "items", item: { title: "text", text: "textarea", image_id: "media" }, max: 6 },
  ],
  cta: [
    { key: "heading", kind: "text", cap: 200 },
    { key: "text", kind: "textarea", cap: 400 },
    { key: "button_label", kind: "text", cap: 60 },
    { key: "button_href", kind: "text", cap: 300 },
  ],
  contact: [
    { key: "heading", kind: "text", cap: 200 },
    { key: "text", kind: "textarea", cap: 1000 },
    { key: "lines", kind: "strings", max: 4 },
  ],
  shop_grid: [
    { key: "heading", kind: "text", cap: 200 },
  ],
  appointment: [
    { key: "heading", kind: "text", cap: 200 },
    { key: "text", kind: "textarea", cap: 400 },
    { key: "button_label", kind: "text", cap: 60 },
  ],
  waitlist: [
    { key: "heading", kind: "text", cap: 200 },
    { key: "text", kind: "textarea", cap: 400 },
    { key: "button_label", kind: "text", cap: 60 },
  ],
};

const LABEL_KEY = {
  title: "editor.prop_title", text: "editor.prop_text", heading: "editor.prop_heading",
  body: "editor.prop_body", image_id: "editor.prop_image", cta_label: "editor.prop_cta_label",
  cta_href: "editor.prop_cta_href", button_label: "editor.prop_cta_label",
  button_href: "editor.prop_cta_href", align: "editor.prop_align",
  items: "editor.prop_items", lines: "editor.prop_lines",
};

function clone(v) { return v == null ? v : JSON.parse(JSON.stringify(v)); }

function slugify(raw) {
  const s = String(raw || "").toLowerCase().replace(/[^a-z0-9-]/g, "-")
    .replace(/-+/g, "-").replace(/^-|-$/g, "").slice(0, 40);
  return s || "page";
}

export function createSectionsPanel({ siteId, mediaList, initialContent, aiEnabled, onChange, onError }) {
  const root = h("div", null);
  let content = initialContent ? clone(initialContent) : null;
  let pageIdx = 0;
  let selIdx = -1;

  const page = () => (content && content.pages[Math.min(pageIdx, content.pages.length - 1)]) || null;

  function emit(renderAfter = true) {
    if (!content) return;
    content.pages.forEach((p) => p.sections.forEach((s, i) => { s.id = "sec" + (i + 1); }));
    onChange(clone(content));
    if (renderAfter) render();
  }

  function previewText(sec) {
    const p = sec.props || {};
    return p.heading || p.title || (Array.isArray(p.items) && p.items[0]
      ? (typeof p.items[0] === "string" ? p.items[0] : p.items[0].title) : "") || "";
  }

  function mediaSelect(current, onPick) {
    const sel = selectInput([{ value: "", label: t("editor.prop_none"), selected: !current }]
      .concat((mediaList || []).map((m) => ({
        value: String(m.id), label: m.original_name, selected: String(m.id) === String(current),
      }))));
    sel.addEventListener("change", () => onPick(sel.value ? Number(sel.value) : null));
    return sel;
  }

  function stringField(key, value, cap, onInput) {
    const input = textInput({ value: value || "", maxlength: cap || undefined });
    input.addEventListener("input", () => onInput(input.value));
    return field(t(LABEL_KEY[key] || key), input);
  }

  function textareaField(key, value, cap, onInput) {
    const ta = h("textarea", { class: "input", maxlength: cap || undefined, rows: "4" });
    ta.value = value || "";
    ta.addEventListener("input", () => onInput(ta.value));
    return field(t(LABEL_KEY[key] || key), ta);
  }

  function maybeSuggest(fieldEl, sec, key) {
    if (!aiEnabled) return;
    const kind = sec.type === "hero" && (key === "title" || key === "text") ? "hero_text"
      : ((sec.type === "text" && key === "body") || (sec.type === "cta" && key === "text")) ? "section_text" : null;
    if (!kind) return;
    fieldEl.appendChild(button(t("editor.ai_suggest"), { size: "sm", kind: "ghost", onClick: async () => {
      try {
        const r = await api.post(`/api/sites/${siteId}/ai/suggest`, {
          kind, section_type: sec.type,
          heading: sec.props.heading || sec.props.title || "", current: sec.props[key] || "",
        });
        if (r.suggestion) {
          sec.props[key] = r.suggestion;
          const inp = fieldEl.querySelector("input, textarea");
          if (inp) inp.value = r.suggestion;
          emit(false);
        }
      } catch (e) { onError(e); }
    } }));
  }

  function propForm(sec) {
    const wrap = h("div", null);
    const schema = SCHEMA[sec.type] || [];
    schema.forEach((f) => {
      if (f.kind === "text") {
        const el = stringField(f.key, sec.props[f.key], f.cap, (v) => {
          sec.props[f.key] = v; emit(false);
        });
        maybeSuggest(el, sec, f.key);
        wrap.appendChild(el);
      } else if (f.kind === "textarea") {
        const el = textareaField(f.key, sec.props[f.key], f.cap, (v) => {
          sec.props[f.key] = v; emit(false);
        });
        maybeSuggest(el, sec, f.key);
        wrap.appendChild(el);
      } else if (f.kind === "media") {
        wrap.appendChild(field(t(LABEL_KEY[f.key]), mediaSelect(sec.props[f.key], (v) => {
          sec.props[f.key] = v; emit();
        })));
      } else if (f.kind === "align") {
        const sel = selectInput([
          { value: "center", label: t("editor.prop_align_center"), selected: sec.props.align !== "left" },
          { value: "left", label: t("editor.prop_align_left"), selected: sec.props.align === "left" },
        ]);
        sel.addEventListener("change", () => { sec.props.align = sel.value; emit(); });
        wrap.appendChild(field(t("editor.prop_align"), sel));
      } else if (f.kind === "strings") {
        if (!Array.isArray(sec.props[f.key])) sec.props[f.key] = [];
        const host = h("div", null, h("span", { class: "field-label", text: t(LABEL_KEY[f.key]) }));
        sec.props[f.key].forEach((val, i) => {
          const inp = textInput({ value: val || "", maxlength: 120 });
          inp.addEventListener("input", () => { sec.props[f.key][i] = inp.value; emit(false); });
          host.appendChild(h("div", { class: "u-flex-gap8" }, inp,
            button(t("editor.prop_remove"), { size: "sm", kind: "ghost", onClick: () => {
              sec.props[f.key].splice(i, 1); emit();
            } })));
        });
        if (sec.props[f.key].length < f.max) {
          host.appendChild(button(t("editor.prop_add_item"), { size: "sm", kind: "subtle", onClick: () => {
            sec.props[f.key].push(""); emit();
          } }));
        }
        wrap.appendChild(host);
      } else if (f.kind === "items") {
        if (!Array.isArray(sec.props[f.key])) sec.props[f.key] = [];
        const host = h("div", null, h("span", { class: "field-label", text: t(LABEL_KEY[f.key]) }));
        sec.props[f.key].forEach((item, i) => {
          const box = h("div", { class: "prop-item" });
          Object.entries(f.item).forEach(([k, kind2]) => {
            if (kind2 === "media") {
              box.appendChild(field(t(LABEL_KEY[k]), mediaSelect(item[k], (v) => {
                item[k] = v; emit();
              })));
            } else if (kind2 === "textarea") {
              box.appendChild(textareaField(k, item[k], 300, (v) => { item[k] = v; emit(false); }));
            } else {
              box.appendChild(stringField(k, item[k], 200, (v) => { item[k] = v; emit(false); }));
            }
          });
          box.appendChild(button(t("editor.prop_remove"), { size: "sm", kind: "ghost", onClick: () => {
            sec.props[f.key].splice(i, 1); emit();
          } }));
          host.appendChild(box);
        });
        if (sec.props[f.key].length < f.max) {
          host.appendChild(button(t("editor.prop_add_item"), { size: "sm", kind: "subtle", onClick: () => {
            const blank = {};
            Object.keys(f.item).forEach((k) => { blank[k] = f.item[k] === "media" ? null : ""; });
            sec.props[f.key].push(blank); emit();
          } }));
        }
        wrap.appendChild(host);
      }
    });
    return wrap;
  }

  function render() {
    root.replaceChildren();
    if (!content || !content.pages) {
      root.appendChild(h("div", { class: "card" },
        h("h3", { text: t("editor.sections_intro_title") }),
        h("p", { class: "muted", text: t("editor.sections_intro_text") }),
        button(t("editor.sections_enable"), { onClick: async () => {
          try {
            const r = await api.post(`/api/sites/${siteId}/content/initialize`, {});
            content = clone((r.draft && r.draft.content) || r.content);
            selIdx = -1;
            emit();
            toast(t("editor.saved"), "success");
          } catch (e) { onError(e); }
        } })));
      return;
    }

    // Theme card
    const theme = content.theme || {};
    const colorPick = textInput({ type: "color", value: theme.brand || "#2563eb" });
    const colorText = textInput({ value: theme.brand || "#2563eb" });
    const pick = () => { theme.brand = colorText.value || colorPick.value; content.theme = theme; emit(false); };
    colorPick.addEventListener("input", () => { colorText.value = colorPick.value; pick(); });
    colorText.addEventListener("input", () => {
      if (/^#[0-9a-fA-F]{6}$/.test(colorText.value)) colorPick.value = colorText.value;
      pick();
    });
    const fontSel = (cur, apply) => {
      const sel = selectInput([
        { value: "inter", label: t("editor.font_inter"), selected: cur !== "noto" },
        { value: "noto", label: t("editor.font_noto"), selected: cur === "noto" },
      ]);
      sel.addEventListener("change", () => { apply(sel.value); emit(false); });
      return sel;
    };
    const radiusSel = selectInput(["sm", "md", "lg"].map((r) => ({
      value: r, label: t("editor.radius_" + r), selected: (theme.radius || "md") === r,
    })));
    radiusSel.addEventListener("change", () => { theme.radius = radiusSel.value; emit(false); });
    const heroStyleSel = selectInput(["classic", "left", "dark", "minimal"].map((s) => ({
      value: s, label: t("editor.hero_style_" + s), selected: (theme.hero_style || "classic") === s,
    })));
    heroStyleSel.addEventListener("change", () => { theme.hero_style = heroStyleSel.value; emit(false); });
    root.appendChild(h("div", { class: "card card-gap" },
      h("h3", { text: t("editor.sections_theme") }),
      field(t("editor.sections_brand_color"), h("span", null, colorPick, " ", colorText)),
      field(t("editor.sections_heading_font"), fontSel(theme.heading_font, (v) => { theme.heading_font = v; })),
      field(t("editor.sections_body_font"), fontSel(theme.body_font, (v) => { theme.body_font = v; })),
      field(t("editor.sections_radius"), radiusSel),
      field(t("editor.sections_hero_style"), heroStyleSel),
      field(t("editor.site_logo"), mediaSelect(theme.logo_image_id, (v) => { theme.logo_image_id = v; emit(false); }))));

    // Pages card
    const cur = page();
    const pageRow = h("div", { class: "u-flex-gap8" });
    content.pages.forEach((p, i) => {
      const b = button(p.title || p.slug, { size: "sm", kind: i === pageIdx ? "" : "ghost" });
      b.setAttribute("aria-pressed", i === pageIdx ? "true" : "false");
      b.addEventListener("click", () => { pageIdx = i; selIdx = -1; render(); });
      pageRow.appendChild(b);
    });
    const newTitle = textInput({ placeholder: t("editor.sections_new_page") });
    pageRow.appendChild(newTitle);
    pageRow.appendChild(button(t("editor.sections_add_page"), { size: "sm", kind: "subtle", onClick: () => {
      if (content.pages.length >= 5) return;
      let slug = slugify(newTitle.value);
      // Reserved slugs: "index" overwrites the homepage; "post-*" collides
      // with blog post output (post-<slug>.html).
      if (slug === "index" || slug.startsWith("post-")) {
        onError && onError(t("editor.sections_reserved_slug"));
        return;
      }
      let n = 2;
      while (content.pages.some((p) => p.slug === slug)) slug = slugify(newTitle.value) + "-" + (n++);
      content.pages.push({ slug, title: newTitle.value || slug, sections: [] });
      pageIdx = content.pages.length - 1; selIdx = -1; emit();
    } }));
    if (pageIdx > 0) {
      pageRow.appendChild(button(t("editor.sections_delete_page"), { size: "sm", kind: "danger", onClick: async () => {
        if (!(await confirmDialog(t("editor.sections_delete_page") + "?"))) return;
        content.pages.splice(pageIdx, 1);
        pageIdx = 0; selIdx = -1; emit();
      } }));
    }
    const seoMetaTitle = textInput({ value: cur.meta_title || "", maxlength: 160 });
    seoMetaTitle.addEventListener("input", () => { cur.meta_title = seoMetaTitle.value; emit(false); });
    const seoMetaDesc = textInput({ value: cur.meta_desc || "", maxlength: 320 });
    seoMetaDesc.addEventListener("input", () => { cur.meta_desc = seoMetaDesc.value; emit(false); });
    root.appendChild(h("div", { class: "card card-gap" },
      h("h3", { text: t("editor.sections_pages") }), pageRow,
      field(t("editor.seo_title"), seoMetaTitle),
      field(t("editor.seo_description"), seoMetaDesc),
      field(t("editor.seo_og_image"), mediaSelect(cur.og_image_id, (v) => { cur.og_image_id = v; emit(false); }))));

    // Sections list + editor
    const listCard = h("div", { class: "card card-gap" },
      h("h3", { text: t("editor.sections_list") }));
    if (!cur || !cur.sections.length) {
      listCard.appendChild(h("p", { class: "muted", text: t("editor.sections_none") }));
    }
    (cur ? cur.sections : []).forEach((sec, i) => {
      const name = t("editor.sec_" + sec.type) + (previewText(sec) ? " — " + previewText(sec) : "")
        + (sec.visible === false ? " (" + t("editor.sections_hidden") + ")" : "");
      const row = h("div", { class: "section-row" + (i === selIdx ? " sel" : ""), role: "button", tabindex: "0",
        "aria-label": name },
        h("span", { class: "grow", text: name }),
        button("↑", { size: "sm", kind: "ghost", onClick: () => {
          if (i === 0) return;
          [cur.sections[i - 1], cur.sections[i]] = [cur.sections[i], cur.sections[i - 1]];
          selIdx = i - 1; emit();
        } }),
        button("↓", { size: "sm", kind: "ghost", onClick: () => {
          if (i >= cur.sections.length - 1) return;
          [cur.sections[i + 1], cur.sections[i]] = [cur.sections[i], cur.sections[i + 1]];
          selIdx = i + 1; emit();
        } }),
        button(t("editor.sections_duplicate"), { size: "sm", kind: "ghost", onClick: () => {
          const dup = clone(sec);
          cur.sections.splice(i + 1, 0, dup); selIdx = i + 1; emit();
        } }),
        button(sec.visible === false ? t("editor.sections_show") : t("editor.sections_hide"),
          { size: "sm", kind: "ghost", onClick: () => { sec.visible = sec.visible === false; emit(); } }),
        button(t("editor.sections_delete"), { size: "sm", kind: "danger", onClick: async () => {
          if (!(await confirmDialog(t("editor.sections_delete") + "?"))) return;
          cur.sections.splice(i, 1); selIdx = -1; emit();
        } }));
      row.addEventListener("click", (e) => {
        if (e.target.closest("button")) return;
        selIdx = i === selIdx ? -1 : i; render();
      });
      row.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); selIdx = i === selIdx ? -1 : i; render(); }
      });
      listCard.appendChild(row);
    });
    const typeSel = selectInput(TYPES.map((ty) => ({ value: ty, label: t("editor.sec_" + ty) })));
    listCard.appendChild(h("div", { class: "u-flex-gap8" }, typeSel,
      button(t("editor.sections_add_section"), { size: "sm", onClick: () => {
        if (cur.sections.length >= 12) return;
        const blank = {};
        (SCHEMA[typeSel.value] || []).forEach((f) => {
          blank[f.key] = f.kind === "items" ? [] : f.kind === "strings" ? [] : f.kind === "align" ? "center" : f.kind === "media" ? null : "";
        });
        cur.sections.push({ id: "sec" + (cur.sections.length + 1), type: typeSel.value, visible: true, props: blank });
        selIdx = cur.sections.length - 1; emit();
      } })));
    root.appendChild(listCard);

    const sel = cur && selIdx >= 0 ? cur.sections[selIdx] : null;
    root.appendChild(h("div", { class: "card" },
      h("h3", { text: sel ? t("editor.sec_" + sel.type) : t("editor.sections_list") }),
      sel ? propForm(sel) : h("p", { class: "muted", text: t("editor.sections_select_hint") })));
  }

  render();
  return root;
}
