/* Shop-3 storefront cart (same-origin, no deps).
   Reads subdomain from the script tag: <script data-subdomain="..." src="/assets/js/shop-cart.js">.
   Cart lives in localStorage; checkout POSTs to /api/public/sites/<sub>/orders
   where prices/stock are re-validated server-side. */
(function () {
  "use strict";
  var tag = document.querySelector('script[data-subdomain]');
  if (!tag) return;
  var SUB = tag.getAttribute("data-subdomain") || "";
  if (!SUB) return;
  var bn = (document.documentElement.getAttribute("lang") || "").indexOf("bn") === 0;
  var L = bn ? {
    cart: "Cart", empty: "Cart খালি — আগে পণ্য যোগ করুন।", name: "আপনার নাম", phone: "মোবাইল নম্বর",
    address: "ঠিকানা", delivery: "Home Delivery", pickup: "দোকান থেকে নিন", place: "Order করুন",
    sending: "পাঠানো হচ্ছে…", failed: "Order পাঠানো যায়নি — আবার চেষ্টা করুন।",
    done: "Order হয়ে গেছে!", code: "আপনার Order Code", total: "সর্বমোট",
    discount: "Discount code (optional)", discountApplied: "Discount",
  } : {
    cart: "Cart", empty: "Your cart is empty — add a product first.", name: "Your name", phone: "Phone number",
    address: "Address", delivery: "Home delivery", pickup: "Pickup from shop", place: "Place order",
    sending: "Sending…", failed: "Could not place the order — please try again.",
    done: "Order placed!", code: "Your order code", total: "Total",
    discount: "Discount code (optional)", discountApplied: "Discount",
  };
  var KEY = "oxy_cart_" + SUB;

  function load() {
    try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch (e) { return []; }
  }
  function save(items) {
    try { localStorage.setItem(KEY, JSON.stringify(items)); } catch (e) { /* private mode */ }
  }
  function count() {
    return load().reduce(function (a, i) { return a + (i.qty || 0); }, 0);
  }
  function paintCount() {
    document.querySelectorAll(".shop-count").forEach(function (el) {
      var n = count();
      el.textContent = n ? (L.cart + ": " + n) : "";
    });
  }
  function addFromButton(btn) {
    var card = btn.closest("[data-product-id]");
    if (!card) return;
    var pid = Number(card.getAttribute("data-product-id"));
    var sel = card.querySelector(".shop-variant");
    var vid = sel && sel.value ? Number(sel.value) : null;
    var items = load();
    var found = null;
    items.forEach(function (i) { if (i.product_id === pid && i.variant_id === vid) found = i; });
    if (found) found.qty = Math.min(99, (found.qty || 1) + 1);
    else items.push({ product_id: pid, variant_id: vid, qty: 1 });
    save(items);
    paintCount();
  }

  function textEl(tagName, text) {
    var el = document.createElement(tagName);
    el.textContent = text;
    return el;
  }
  function field(labelText, input) {
    var label = document.createElement("label");
    label.appendChild(document.createTextNode(labelText));
    label.appendChild(input);
    return label;
  }

  function openCheckout(bar) {
    var existing = document.querySelector(".shop-form");
    if (existing) { existing.remove(); return; }
    if (!count()) {
      var msg = textEl("p", L.empty);
      bar.parentNode.insertBefore(msg, bar.nextSibling);
      return;
    }
    var form = document.createElement("form");
    form.className = "shop-form";
    var nameI = document.createElement("input"); nameI.required = true; nameI.maxLength = 120; nameI.autocomplete = "name";
    var phoneI = document.createElement("input"); phoneI.required = true; phoneI.maxLength = 25; phoneI.autocomplete = "tel"; phoneI.inputMode = "tel";
    var addrI = document.createElement("textarea"); addrI.rows = 2; addrI.maxLength = 500;
    var codeI = document.createElement("input"); codeI.maxLength = 40; codeI.autocomplete = "off";
    var typeSel = document.createElement("select");
    [ ["delivery", L.delivery], ["pickup", L.pickup] ].forEach(function (opt) {
      var o = document.createElement("option");
      o.value = opt[0]; o.textContent = opt[1];
      typeSel.appendChild(o);
    });
    var status = document.createElement("p");
    status.setAttribute("aria-live", "polite");
    var submit = document.createElement("button");
    submit.type = "submit";
    submit.className = "shop-checkout hero-btn hero-btn--accent";
    submit.textContent = L.place;
    form.appendChild(field(L.name, nameI));
    form.appendChild(field(L.phone, phoneI));
    form.appendChild(field(L.address, addrI));
    form.appendChild(field(L.delivery + " / " + L.pickup, typeSel));
    form.appendChild(field(L.discount, codeI));
    form.appendChild(submit);
    form.appendChild(status);
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      status.textContent = L.sending;
      submit.disabled = true;
      fetch("/api/public/sites/" + encodeURIComponent(SUB) + "/orders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          customer_name: nameI.value.trim(),
          customer_phone: phoneI.value.trim(),
          customer_address: addrI.value.trim(),
          delivery_type: typeSel.value,
          discount_code: codeI.value.trim(),
          items: load(),
        }),
      }).then(function (r) {
        return r.json().then(function (body) { return { ok: r.ok, body: body }; });
      }).then(function (res) {
        submit.disabled = false;
        if (!res.ok) {
          status.textContent = (res.body && res.body.detail) ? String(res.body.detail) : L.failed;
          return;
        }
        save([]);
        paintCount();
        form.replaceChildren();
        form.appendChild(textEl("p", L.done));
        form.appendChild(textEl("p", L.code + ": " + res.body.public_code));
        if (res.body.discount_bdt) {
          form.appendChild(textEl("p", L.discountApplied + ": -৳" + Number(res.body.discount_bdt || 0).toLocaleString()));
        }
        form.appendChild(textEl("p", L.total + ": ৳" + Number(res.body.total_bdt || 0).toLocaleString()));
      }).catch(function () {
        submit.disabled = false;
        status.textContent = L.failed;
      });
    });
    bar.parentNode.insertBefore(form, bar.nextSibling);
  }

  document.querySelectorAll(".shop-add").forEach(function (b) {
    b.addEventListener("click", function () { addFromButton(b); });
  });
  document.querySelectorAll(".shop-checkout").forEach(function (b) {
    b.addEventListener("click", function () { openCheckout(b); });
  });
  paintCount();
})();
