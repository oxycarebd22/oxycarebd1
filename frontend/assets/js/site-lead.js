/* Published-site lead forms (appointment / waitlist): same-origin, no deps.
   Finds form[data-lead-form] rendered by _lead_form_html and POSTs JSON to
   /api/public/sites/<sub>/leads, where the server re-checks that the site is
   published and has a visible section of this kind. Success/error copy comes
   from the form's data-success/data-error attributes (already localized by
   the renderer), so this file needs no language table. */
(function () {
  "use strict";
  document.querySelectorAll("form[data-lead-form]").forEach(function (form) {
    var status = form.querySelector(".lead-status");
    var submit = form.querySelector('button[type="submit"]');
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var sub = form.getAttribute("data-subdomain") || "";
      var body = { kind: form.getAttribute("data-kind") || "" };
      form.querySelectorAll("input[name], textarea[name]").forEach(function (el) {
        body[el.name] = el.value.trim();
      });
      if (submit) submit.disabled = true;
      if (status) status.textContent = "";
      fetch("/api/public/sites/" + encodeURIComponent(sub) + "/leads", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }).then(function (r) {
        return r.json().then(function (data) { return { ok: r.ok, data: data }; });
      }).then(function (res) {
        if (submit) submit.disabled = false;
        if (!res.ok) {
          if (status) status.textContent = (res.data && res.data.detail)
            ? String(res.data.detail) : (form.getAttribute("data-error") || "");
          return;
        }
        form.reset();
        if (status) status.textContent = form.getAttribute("data-success") || "";
      }).catch(function () {
        if (submit) submit.disabled = false;
        if (status) status.textContent = form.getAttribute("data-error") || "";
      });
    });
  });
})();
