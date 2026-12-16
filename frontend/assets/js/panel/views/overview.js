import { api } from "../api.js";
import { store } from "../store.js";
import { h, tt as t, kpiCard, meterBar, pageHeader, badge, button, emptyState } from "../components.js";
import { sparkline } from "../charts.js";
import { navigate } from "../router.js";

function onboarding(root, me, sites, usage) {
  if (localStorage.getItem("oxy_onboarding_dismissed")) return;
  const mediaCount = me.media_count || 0;
  const steps = [
    { done: !!me.email_verified, label: t("onboarding.verify_email"), go: "#/security" },
    { done: sites.length > 0, label: t("onboarding.create_site"), go: "#/sites" },
    { done: mediaCount > 0, label: t("onboarding.upload_image"), go: "#/media" },
    { done: sites.some((s) => s.status === "published"), label: t("onboarding.publish_site"), go: "#/sites" },
    { done: (me.plan_name && me.plan_name !== "Free"), label: t("onboarding.choose_plan"), go: "#/billing" },
  ];
  const done = steps.filter((s) => s.done).length;
  const pct = Math.round((done / steps.length) * 100);
  const ring = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  ring.setAttribute("viewBox", "0 0 36 36");
  ring.setAttribute("class", "ring");
  ring.setAttribute("role", "img");
  ring.setAttribute("aria-label", t("onboarding.progress", { done, total: steps.length }));
  const bg = document.createElementNS("http://www.w3.org/2000/svg", "circle");
  bg.setAttribute("cx", 18); bg.setAttribute("cy", 18); bg.setAttribute("r", 15.9);
  bg.setAttribute("class", "ring-bg");
  const fg = document.createElementNS("http://www.w3.org/2000/svg", "circle");
  fg.setAttribute("cx", 18); fg.setAttribute("cy", 18); fg.setAttribute("r", 15.9);
  fg.setAttribute("class", "ring-fg");
  fg.setAttribute("pathLength", 100);
  fg.setAttribute("stroke-dasharray", pct + " 100");
  ring.append(bg, fg);
  const list = h("ul", { class: "checklist" });
  steps.forEach((s) => {
    const li = h("li", null,
      h("span", { class: s.done ? "done" : "", text: (s.done ? "✓ " : "○ ") + s.label }));
    if (!s.done) li.appendChild(document.createTextNode(" "),
      button(t("common.go") || "Go", { size: "sm", kind: "ghost", onClick: () => navigate(s.go) }));
    list.appendChild(li);
  });
  const card = h("section", { class: "card onboarding" },
    h("div", { class: "u-flex-gap10" }, ring,
      h("div", null, h("h2", { text: t("onboarding.title") }),
        h("p", { class: "muted", text: t("onboarding.progress", { done, total: steps.length }) }))),
    list,
    button(t("onboarding.dismiss"), { kind: "ghost", size: "sm", onClick: () => { localStorage.setItem("oxy_onboarding_dismissed", "1"); card.remove(); } }));
  root.appendChild(card);
}

export async function overview(root) {
  const me = store.me || (store.me = await api.get("/api/auth/me"));
  const wrap = h("div", null);
  wrap.appendChild(pageHeader("dash.overview"));
  const heading = h("p", { class: "muted", text: t("panel.welcome_back", { name: me.name || "" }) });
  wrap.appendChild(heading);
  const statsHost = h("div", null);
  const panels = h("div", { class: "grid-2 u-mt8" },
    h("section", { class: "card" }, h("h2", { text: t("dash.top_site") }), h("div", { id: "ov-top" })),
    h("section", { class: "card" }, h("h2", { text: t("notifications.title") }), h("div", { id: "ov-activity" })));
  wrap.append(statsHost, panels);
  root.appendChild(wrap);
  onboarding(wrap, me, [], {});

  const [usage, sites, activity, announcements] = await Promise.all([
    api.get("/api/me/usage").catch(() => null),
    api.get("/api/sites").catch(() => []),
    api.get("/api/me/activity?page=1&page_size=8").catch(() => ({ items: [] })),
    api.get("/api/announcements/active").catch(() => []),
  ]);
  onboardingCleanup(wrap);
  onboardingFresh(wrap, me, sites, usage);

  if (announcements && announcements.length) {
    const banner = h("div", { class: "alert", role: "status" }, h("strong", { text: announcements[0].text }));
    wrap.insertBefore(banner, statsHost);
  }
  if (usage && usage.over_limit) {
    wrap.insertBefore(h("div", { class: "alert alert-warning", role: "alert", text: t("billing.over_limit_warning") }), statsHost);
  }

  async function loadStats(range) {
    statsHost.replaceChildren();
    const grid = h("div", { class: "stats-grid" });
    let viewsSeries = [], uniquesSeries = [], totals = { views: 0, uniques: 0 };
    let topSite = null, topViews = -1;
    await Promise.all((sites || []).filter((s) => s.status === "published").map(async (s) => {
      try {
        const st = await api.get(`/api/sites/${s.id}/stats?range=${range}`);
        (st.series || []).forEach((row, i) => {
          viewsSeries[i] = (viewsSeries[i] || 0) + row.views;
          uniquesSeries[i] = (uniquesSeries[i] || 0) + row.uniques;
        });
        totals.views += st.totals.views; totals.uniques += st.totals.uniques;
        if (st.totals.views > topViews) { topViews = st.totals.views; topSite = s; }
      } catch (e) { /* ignore per-site failures */ }
    }));
    const spark1 = h("div", null); sparkline(spark1, viewsSeries, { label: t("dash.views_30d") });
    const spark2 = h("div", null); sparkline(spark2, uniquesSeries, { label: t("dash.uniques_30d") });
    grid.append(
      kpiCard("dash.views_30d", totals.views, { spark: spark1, definitionKey: "charts.views" }),
      kpiCard("dash.uniques_30d", totals.uniques, { spark: spark2, definitionKey: "charts.uniques" }),
      kpiCard("dash.published_sites", (sites || []).filter((s) => s.status === "published").length),
      kpiCard("dash.sites_used", `${usage ? usage.sites.used : sites.length} / ${usage ? usage.sites.limit : "—"}`),
      kpiCard("dash.current_plan", usage ? usage.plan : (me.plan_name || "—")));
    const storageCard = h("div", null);
    if (usage) storageCard.appendChild(meterBar(usage.storage_mb.used, usage.storage_mb.limit));
    const storageMeta = [`${usage ? usage.storage_mb.used : 0} / ${usage ? usage.storage_mb.limit : "—"} MB`,
      ...(usage && usage.renews_at ? [t("dash.renews_in", { days: Math.max(0, Math.ceil((new Date(usage.renews_at) - Date.now()) / 86400000)) })] : [])].join(" · ");
    grid.appendChild(h("article", { class: "card" }, h("h3", { text: t("dash.storage_used") }), storageCard,
      h("p", { class: "muted" }, storageMeta)));
    statsHost.appendChild(grid);
    const topHost = wrap.querySelector("#ov-top");
    if (topHost) {
      topHost.replaceChildren(topSite
        ? h("p", null, h("strong", { text: topSite.name }), document.createTextNode(" — " + topViews + " " + t("charts.views")))
        : emptyState("dash.top_site_empty", "dash.top_site_empty_text"));
    }
  }

  const rangeRow = h("div", { class: "u-flex-gap8" });
  ["7d", "30d", "90d"].forEach((r) => {
    rangeRow.appendChild(button(t("dash.range_" + r), { size: "sm", kind: "subtle", onClick: () => loadStats(r) }));
  });
  statsHost.parentNode.insertBefore(rangeRow, statsHost);
  await loadStats("30d");

  const actHost = wrap.querySelector("#ov-activity");
  if (actHost) {
    actHost.replaceChildren();
    (activity.items || []).forEach((a) => {
      actHost.appendChild(h("p", { class: "u-rowline" }, badge(a.type), document.createTextNode(" " + (a.created_at ? window.I18N.formatDate(a.created_at) : ""))));
    });
    if (!(activity.items || []).length) actHost.appendChild(emptyState("dash.activity_empty", "dash.activity_empty_text"));
  }
  const quick = h("div", { class: "u-flex-gap8 u-mt8" },
    button(t("dash.new_site"), { onClick: () => navigate("#/sites") }),
    button(t("dash.upload_image"), { kind: "subtle", onClick: () => navigate("#/media") }),
    button(t("dash.open_ticket"), { kind: "subtle", onClick: () => navigate("#/support") }),
    button(t("dash.upgrade_plan"), { kind: "ghost", onClick: () => navigate("#/billing") }));
  wrap.appendChild(h("section", { class: "card" }, h("h2", { text: t("dash.quick_actions") }), quick));
}

function onboardingCleanup(root) {
  const old = root.querySelector(".onboarding");
  if (old) old.remove();
}
function onboardingFresh(root, me, sites) {
  // Re-render with real site list once loaded (first render had none).
  const holder = h("div", null);
  onboarding(holder, me, sites, null);
  const fresh = holder.querySelector(".onboarding");
  if (fresh) root.insertBefore(fresh, root.children[1] || null);
}
