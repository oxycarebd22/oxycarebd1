import { api } from "../api.js";
import { store } from "../store.js";
import { h, tt as t, field, textInput, button, pageHeader, toast, badge, emptyState } from "../components.js";

export async function security(root) {
  const wrap = h("div", null, pageHeader("security.title"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };
  wrap.appendChild(errBox);
  root.appendChild(wrap);

  let me = store.me;
  try { me = store.me = await api.get("/api/auth/me"); } catch (e) { /* limited-scope token: enrol-only */ }
  if (store.limited || (me && me.must_change_password)) {
    wrap.appendChild(h("div", { class: "alert alert-warning", role: "alert", text: t(store.limited ? "security.enroll_required" : "security.change_password") }));
  }

  // Change password
  const curI = textInput({ id: "sec-current", type: "password", autocomplete: "current-password" });
  const newI = textInput({ id: "sec-new", type: "password", autocomplete: "new-password" });
  const pwForm = h("form", { class: "card card-gap", novalidate: "" },
    h("h2", { text: t("security.change_password") }),
    field(t("security.current_password"), curI),
    field(t("security.new_password"), newI),
    button(t("security.change_password"), { type: "submit" }));
  pwForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/auth/change-password", { current_password: curI.value, new_password: newI.value });
      toast(t("security.password_changed"), "success");
      if (store.me) store.me.must_change_password = false;
      location.hash = "#/overview";
    } catch (err) { showErr(err); }
  });
  wrap.appendChild(pwForm);

  // Email verification status
  const emailCard = h("section", { class: "card card-gap" }, h("h2", { text: t("security.email_status") }));
  if (me) {
    emailCard.appendChild(h("p", null,
      me.email_verified ? badge(t("security.verified"), "success") : badge(t("security.not_verified"), "warning")));
    if (!me.email_verified) {
      emailCard.appendChild(button(t("security.resend_verification"), { size: "sm", onClick: async () => {
        try { await api.post("/api/auth/resend-verification", {}); toast(t("editor.saved"), "success"); } catch (e) { showErr(e); }
      } }));
    }
  }
  wrap.appendChild(emailCard);

  // 2FA
  const twofa = h("section", { class: "card card-gap" }, h("h2", { text: t("security.two_factor") }),
    h("p", null, me && me.totp_enabled ? badge(t("security.verified"), "success") : badge(t("security.not_verified"), "warning")));
  const enrollHost = h("div", null);
  const codeI = textInput({ id: "2fa-code", autocomplete: "off" });
  const recoveryHost = h("div", null);
  enrollHost.appendChild(button(me && me.totp_enabled ? t("security.disable_2fa") : t("security.enable_2fa"), {
    onClick: async () => {
      try {
        const r = await api.post("/api/auth/2fa/enroll", {});
        enrollHost.replaceChildren(
          h("p", { text: t("security.authenticator_hint") }),
          h("p", null, h("strong", { text: t("security.secret_key") + ": " }), h("code", { text: r.secret || "" })),
          h("p", { class: "muted", text: r.otpauth_uri || "" }));
        if (r.qr_svg) {
          const parsed = new DOMParser().parseFromString(r.qr_svg, "image/svg+xml");
          const node = document.importNode(parsed.documentElement, true);
          node.setAttribute("class", "qr-svg");
          node.setAttribute("role", "img");
          node.setAttribute("aria-label", "QR");
          enrollHost.appendChild(node);
        }
        enrollHost.appendChild(field(t("security.enter_code"), codeI));
        enrollHost.appendChild(button(t("security.verify_code"), { onClick: async () => {
          try {
            const v = await api.post("/api/auth/2fa/verify", { code: codeI.value });
            recoveryHost.replaceChildren(h("h3", { text: t("security.recovery_codes") }),
              h("p", { class: "alert alert-warning", text: t("security.recovery_once") }),
              h("pre", { class: "recovery-list", text: (v.recovery_codes || []).join("\n") }));
            if (store.me) store.me.totp_enabled = true;
            toast(t("security.password_changed"), "success");
          } catch (e) { showErr(e); }
        } }));
      } catch (e) { showErr(e); }
    },
  }));
  const disablePwI = textInput({ id: "2fa-disable-pw", type: "password" });
  const disableCodeI = textInput({ id: "2fa-disable-code" });
  const disableForm = h("form", { novalidate: "" },
    h("p", { class: "muted", text: t("security.disable_hint") }),
    field(t("security.current_password"), disablePwI),
    field(t("security.enter_code"), disableCodeI),
    button(t("security.disable_2fa"), { kind: "danger", type: "submit" }));
  disableForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/auth/2fa/disable", { password: disablePwI.value, code: disableCodeI.value });
      toast(t("security.password_changed"), "success");
      if (store.me) store.me.totp_enabled = false;
    } catch (err) { showErr(err); }
  });
  twofa.append(enrollHost, recoveryHost, disableForm);
  wrap.appendChild(twofa);

  // Sessions
  const sessCard = h("section", { class: "card" }, h("h2", { text: t("security.sessions") }), h("div", { id: "sess-host" }));
  wrap.appendChild(sessCard);
  try {
    const sessions = await api.get("/api/auth/sessions");
    const host = sessCard.querySelector("#sess-host");
    (sessions || []).forEach((s) => {
      host.appendChild(h("div", { class: "u-rowline u-flex-gap10" },
        h("span", { text: (s.current ? t("security.current_session") + " · " : "") + (s.ip_prefix || "") }),
        h("span", { class: "muted", text: s.user_agent || "" }),
        button(t("security.revoke"), { size: "sm", kind: "danger", onClick: async () => {
          try { await api.del(`/api/auth/sessions/${s.id}`); toast(t("security.session_revoked"), "success"); s.id && security(root); }
          catch (e) { showErr(e); }
        } })));
    });
    if (!(sessions || []).length) host.appendChild(emptyState("security.sessions_empty", "security.sessions_empty_text"));
  } catch (e) { /* limited token cannot list sessions */ }
}
