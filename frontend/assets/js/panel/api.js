/* API client: in-memory access token, silent refresh via HttpOnly cookie,
   error translation by `code` first, then English detail fallback. */
import { store } from "./store.js";

const t = (k, v) => window.t(k, v);
let refreshPromise = null;

export function translateError(data, fallback) {
  if (data && data.code) {
    const key = "errors." + data.code;
    const translated = t(key);
    if (translated !== key) {
      let msg = translated;
      if (data.params) {
        Object.keys(data.params).forEach((k) => { msg = msg.split("{" + k + "}").join(String(data.params[k])); });
      }
      return msg;
    }
  }
  const detail = data && typeof data.detail === "string" ? data.detail : fallback;
  return window.I18N.translateServerError(detail);
}

export function refreshOnce() {
  if (window.OXY_STATIC_PREVIEW) return Promise.resolve(false);
  if (!refreshPromise) {
    refreshPromise = fetch(location.origin + "/api/auth/refresh", { method: "POST", credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data && data.token) { store.setToken(data.token); return true; }
        return false;
      })
      .catch(() => false)
      .finally(() => { refreshPromise = null; });
  }
  return refreshPromise;
}

export async function request(path, opts = {}) {
  if (window.OXY_STATIC_PREVIEW) throw new Error(t("errors.static_backend_unavailable"));
  const headers = {};
  if (!opts.form) headers["Content-Type"] = "application/json";
  if (store.tokenValue()) headers["Authorization"] = "Bearer " + store.tokenValue();
  if (opts.headers) Object.assign(headers, opts.headers);
  const r = await fetch(location.origin + path, {
    method: opts.method || "GET",
    credentials: "same-origin",
    headers,
    body: opts.form ? opts.body : (opts.body != null ? JSON.stringify(opts.body) : undefined),
  });
  const txt = await r.text();
  let data = null;
  try { data = txt ? JSON.parse(txt) : null; } catch (e) { data = null; }
  if (!r.ok) {
    if (r.status === 401 && !opts._retried && path.indexOf("/api/auth/") !== 0) {
      const ok = await refreshOnce();
      if (ok) return request(path, Object.assign({}, opts, { _retried: true }));
    }
    const err = new Error(translateError(data, "Request failed"));
    err.status = r.status;
    err.code = data && data.code;
    err.data = data;
    throw err;
  }
  return data;
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: "POST", body }),
  put: (path, body) => request(path, { method: "PUT", body }),
  patch: (path, body) => request(path, { method: "PATCH", body }),
  del: (path, body) => request(path, { method: "DELETE", body: body || {} }),
  request,
};

export async function download(path, filename) {
  if (window.OXY_STATIC_PREVIEW) throw new Error(t("errors.static_backend_unavailable"));
  const headers = {};
  if (store.tokenValue()) headers["Authorization"] = "Bearer " + store.tokenValue();
  const r = await fetch(location.origin + path, { credentials: "same-origin", headers });
  if (!r.ok) throw new Error(translateError(await r.json().catch(() => null), "Download failed"));
  const blob = await r.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
