/* Panel store: access token in memory only (never web storage), me, theme/density. */
export const store = {
  token: "",
  me: null,
  limited: false,
  theme: localStorage.getItem("oxy_theme") || "light",
  density: localStorage.getItem("oxy_density") || "comfortable",
  setToken(v) { this.token = v || ""; },
  tokenValue() { return this.token; },
  applyPrefs() {
    document.documentElement.setAttribute("data-theme", this.theme);
    document.documentElement.setAttribute("data-density", this.density);
    localStorage.setItem("oxy_theme", this.theme);
    localStorage.setItem("oxy_density", this.density);
  },
  toggleTheme() {
    this.theme = this.theme === "dark" ? "light" : "dark";
    this.applyPrefs();
  },
  toggleDensity() {
    this.density = this.density === "compact" ? "comfortable" : "compact";
    this.applyPrefs();
  },
  isStaff() { return !!this.me && ["employee", "regional_manager", "admin", "super_admin"].includes(this.me.role); },
  isAdmin() { return !!this.me && ["regional_manager", "admin", "super_admin"].includes(this.me.role); },
};
