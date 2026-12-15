import { api, download } from "../api.js";
import { store } from "../store.js";
import { h, tt as t, field, selectInput, button, pageHeader, toast } from "../components.js";

export async function settings(root) {
  const me = store.me || (store.me = await api.get("/api/auth/me").catch(() => null));
  const wrap = h("div", null, pageHeader("settings.title"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };

  const emailToggle = h("input", { type: "checkbox", id: "pref-email" });
  if (me) emailToggle.checked = me.email_notifications !== false;
  emailToggle.addEventListener("change", async () => {
    try { await api.put("/api/me/preferences", { email_notifications: emailToggle.checked }); }
    catch (e) { showErr(e); }
  });

  const themeSel = selectInput([
    { value: "light", label: t("settings.light"), selected: store.theme === "light" },
    { value: "dark", label: t("settings.dark"), selected: store.theme === "dark" },
  ]);
  themeSel.addEventListener("change", () => { store.theme = themeSel.value; store.applyPrefs(); });
  const densitySel = selectInput([
    { value: "comfortable", label: t("settings.comfortable"), selected: store.density === "comfortable" },
    { value: "compact", label: t("settings.compact"), selected: store.density === "compact" },
  ]);
  densitySel.addEventListener("change", () => { store.density = densitySel.value; store.applyPrefs(); });

  const langLinks = h("div", { class: "u-flex-gap8" },
    h("a", { class: "btn btn-ghost btn-sm", href: location.pathname + "?lang=bn-mix", text: "বাংলা (Banglish)" }),
    h("a", { class: "btn btn-ghost btn-sm", href: location.pathname + "?lang=en", text: "English" }));

  wrap.append(errBox,
    h("section", { class: "card card-gap" }, h("h2", { text: t("settings.profile") }),
      me ? h("p", null, h("strong", { text: me.name || "" }), document.createTextNode(" — " + (me.email || "") + " · " + (me.role || ""))) : h("span", null)),
    h("section", { class: "card card-gap" }, h("h2", { text: t("settings.title") }),
      h("label", { class: "u-flex-gap8" }, emailToggle, h("span", { text: t("settings.email_notifications") })),
      field(t("settings.theme"), themeSel),
      field(t("settings.density"), densitySel),
      field(t("settings.language"), langLinks)),
    h("section", { class: "card" }, h("h2", { text: t("settings.export_data") }),
      h("p", { class: "muted", text: t("settings.export_hint") }),
      button(t("settings.export_data"), { onClick: async () => {
        try { await download("/api/me/export", "oxycarebd-export.json"); toast(t("settings.exported"), "success"); }
        catch (e) { showErr(e); }
      } })));
  root.appendChild(wrap);
}
