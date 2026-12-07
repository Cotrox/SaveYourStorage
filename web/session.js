const sessionReady = (async () => {
  const code = new URLSearchParams(location.hash.slice(1)).get("session");
  if (code) {
    history.replaceState(null, "", location.pathname + location.search);
    const response = await fetch("/api/session", { method: "POST", headers: { "X-Launch-Code": code } });
    if (response.ok) {
      const { token } = await response.json();
      sessionStorage.setItem("app-session", token);
    }
  }
  return sessionStorage.getItem("app-session");
})();

async function apiFetch(path, options = {}) {
  const sessionToken = await sessionReady;
  const headers = new Headers(options.headers);
  if (sessionToken) headers.set("Authorization", `Bearer ${sessionToken}`);
  return fetch(path, { ...options, headers });
}
