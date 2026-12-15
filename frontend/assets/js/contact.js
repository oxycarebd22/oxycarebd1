/* Public contact form: POST /api/contact, translated errors, honeypot. */
(function () {
  "use strict";
  var form = document.getElementById("contact-form");
  if (!form) return;
  var errorBox = document.getElementById("contact-error");
  var successBox = document.getElementById("contact-success");
  var btn = document.getElementById("ct-send-btn");

  if (window.OXY_STATIC_PREVIEW) {
    errorBox.classList.remove("alert-error");
    errorBox.classList.add("alert-warning");
    errorBox.textContent = window.t("pages.github_pages_static_notice");
    errorBox.hidden = false;
    Array.prototype.forEach.call(form.elements, function (control) {
      control.disabled = true;
    });
    return;
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    errorBox.hidden = true;
    errorBox.textContent = "";
    successBox.hidden = true;
    window.UI.setLoading(btn, true);
    fetch("/api/contact", {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "application/json" },
      body: JSON.stringify({
        name: document.getElementById("ct-name").value.trim(),
        email: document.getElementById("ct-email").value.trim(),
        subject: document.getElementById("ct-subject").value.trim(),
        message: document.getElementById("ct-message").value,
        website: document.getElementById("ct-website").value
      })
    }).then(function (r) {
      return r.text().then(function (txt) {
        var data = null;
        try { data = txt ? JSON.parse(txt) : null; } catch (err) { data = null; }
        if (!r.ok) {
          var detail = data && typeof data.detail === "string" ? data.detail : "";
          errorBox.textContent = window.I18N.translateServerError(detail);
          errorBox.hidden = false;
          return;
        }
        successBox.hidden = false;
        form.reset();
      });
    }).catch(function () {
      errorBox.textContent = window.t("errors.generic");
      errorBox.hidden = false;
    }).then(function () {
      window.UI.setLoading(btn, false);
    });
  });
})();
