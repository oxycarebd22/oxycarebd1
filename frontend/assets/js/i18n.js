/* Language runtime: dictionary inlined by the server as #i18n-data.
   Default voice is bn-mix (Banglish); ?lang=en gives plain English.
   All dynamic text is applied with textContent only. */
(function () {
  "use strict";
  var dataEl = document.getElementById("i18n-data");
  var dict = {};
  try { dict = dataEl ? JSON.parse(dataEl.textContent || "{}") : {}; } catch (e) { dict = {}; }
  var htmlLang = (document.documentElement.lang || "bn").toLowerCase();
  var lang = htmlLang === "en" ? "en" : "bn-mix";
  if (window.OXY_STATIC_PREVIEW) {
    var requestedLang = new URLSearchParams(location.search).get("lang");
    if (requestedLang === "en") lang = "en";
    else if (requestedLang === "bn" || requestedLang === "bn-mix") lang = "bn-mix";
    if (lang === "en") {
      var englishDataEl = document.getElementById("i18n-data-en");
      if (englishDataEl) {
        try { dict = JSON.parse(englishDataEl.textContent || "{}"); } catch (e) { dict = {}; }
      }
    }
    document.documentElement.lang = lang === "en" ? "en" : "bn";
  }

  function getPath(obj, path) {
    var parts = path.split(".");
    var cur = obj;
    for (var i = 0; i < parts.length; i++) {
      if (cur == null || typeof cur !== "object") return undefined;
      cur = cur[parts[i]];
    }
    return cur;
  }

  function t(key, vars) {
    var v = getPath(dict, key);
    if (typeof v !== "string") return key;
    if (vars) {
      Object.keys(vars).forEach(function (k) {
        v = v.split("{" + k + "}").join(String(vars[k]));
      });
    }
    return v;
  }

  function applyI18n(root) {
    var scope = root || document;
    scope.querySelectorAll("[data-i18n]").forEach(function (el) {
      el.textContent = t(el.getAttribute("data-i18n"));
    });
    scope.querySelectorAll("[data-i18n-placeholder]").forEach(function (el) {
      el.setAttribute("placeholder", t(el.getAttribute("data-i18n-placeholder")));
    });
    scope.querySelectorAll("[data-i18n-aria-label]").forEach(function (el) {
      el.setAttribute("aria-label", t(el.getAttribute("data-i18n-aria-label")));
    });
    scope.querySelectorAll("[data-i18n-title]").forEach(function (el) {
      el.setAttribute("title", t(el.getAttribute("data-i18n-title")));
    });
  }

  /* Latin digits always. BDT major units, USD cents. Dates: 15 Dec 2026 style. */
  function formatMoney(amount, currency) {
    var cur = String(currency || "BDT").toUpperCase();
    if (cur === "USD") {
      return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(Number(amount) / 100);
    }
    return "৳" + new Intl.NumberFormat("en-US").format(Number(amount));
  }

  function formatDate(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    if (isNaN(d.getTime())) return String(iso);
    return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" }).format(d);
  }

  var ERROR_EXACT = {
    "Login required": "errors.login_required",
    "Invalid or expired token": "errors.invalid_token",
    "User not found or suspended": "errors.user_suspended",
    "Email already registered": "errors.email_registered",
    "Invalid email or password": "errors.invalid_credentials",
    "Site not found": "errors.site_not_found",
    "Subdomain already taken": "errors.subdomain_taken",
    "Hero image not found": "errors.hero_not_found",
    "Plan not found": "errors.plan_not_found",
    "Order not found": "errors.order_not_found",
    "Invoice not found": "errors.invoice_not_found",
    "Ticket not found": "errors.ticket_not_found",
    "User not found": "errors.user_not_found",
    "Message not found": "errors.message_not_found",
    "Media not found": "errors.media_not_found",
    "Media file missing": "errors.media_missing",
    "Only super_admin can change roles": "errors.only_super_role",
    "Unknown role": "errors.bad_role",
    "status must be active|suspended": "errors.bad_status",
    "Free plan does not require payment": "errors.free_no_payment",
    "Already subscribed to this plan": "errors.already_subscribed",
    "SSLCommerz not configured": "errors.ssl_not_configured",
    "Stripe not configured": "errors.stripe_not_configured",
    "Paddle not configured": "errors.paddle_not_configured",
    "Paddle not implemented yet": "errors.paddle_not_implemented",
    "Site suspended by admin": "errors.site_suspended",
    "Empty file": "errors.empty_file",
    "File too large": "errors.file_big",
    "color must be like #2563eb": "errors.bad_color",
    "Please enter your name (2-120 characters).": "errors.invalid_name_contact",
    "Please enter a valid email address.": "errors.invalid_email_contact",
    "Message must be between 10 and 5000 characters.": "errors.message_length",
    "Too many messages. Please try again later.": "errors.rate_limit",
    "source_lang must be en or bn": "errors.source_lang_bad",
    "Stripe webhook secret not configured": "errors.webhook_secret"
  };

  function translateServerError(detail) {
    if (detail == null) return t("errors.generic");
    var s = String(detail);
    if (ERROR_EXACT[s]) return t(ERROR_EXACT[s]);
    var m;
    if (/^Unknown template\./.test(s)) return t("errors.unknown_template");
    if ((m = s.match(/^Unknown gateway: (.+)$/))) return t("errors.unknown_gateway", { gateway: m[1] });
    if ((m = s.match(/^(.+) only supports (\w+); got (\w+)\./))) {
      return t("errors.gateway_currency", { gateway: m[1], expected: m[2], currency: m[3] });
    }
    if ((m = s.match(/^Plan not available in (\w+)$/))) return t("errors.plan_unavailable", { currency: m[1] });
    if (/^SSLCommerz (error|request failed)/.test(s)) return t("errors.ssl_failed");
    if (/^Stripe error:/.test(s)) return t("errors.stripe_failed");
    if (/^Only images allowed:/.test(s)) return t("errors.images_only");
    if (/^Webhook signature verification failed/.test(s)) return t("errors.webhook_sig");
    if (/^Requires role:/.test(s)) return t("errors.generic");
    return s; /* unknown messages shown unchanged */
  }

  window.I18N = {
    lang: lang,
    dict: dict,
    t: t,
    apply: applyI18n,
    formatMoney: formatMoney,
    formatDate: formatDate,
    translateServerError: translateServerError
  };
  window.t = t;

  function boot() { applyI18n(document); }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else { boot(); }
})();
