const PORTALS = [
  { key: "linkedin", name: "LinkedIn", domain: "linkedin.com", authCookie: "li_at", loginUrl: "https://www.linkedin.com/login" },
  { key: "naukri", name: "Naukri", domain: "naukri.com", authCookie: "nauk_acc", loginUrl: "https://www.naukri.com/nlogin/login" },
  { key: "indeed", name: "Indeed", domain: "indeed.com", authCookie: "SHARED_SESSION", loginUrl: "https://secure.indeed.com/auth" },
  { key: "glassdoor", name: "Glassdoor", domain: "glassdoor.com", authCookie: "gdId", loginUrl: "https://www.glassdoor.com/profile/login_input.htm" },
  { key: "upwork", name: "Upwork", domain: "upwork.com", authCookie: "oauth2_global_js_token", loginUrl: "https://www.upwork.com/ab/account-security/login" },
  { key: "jobright", name: "Jobright", domain: "jobright.ai", authCookie: null, loginUrl: "https://jobright.ai/" },
  { key: "monster", name: "Monster", domain: "monster.com", authCookie: null, loginUrl: "https://www.monster.com/" },
  { key: "workindia", name: "WorkIndia", domain: "workindia.in", authCookie: null, loginUrl: "https://www.workindia.in/" }
];

const DEFAULT_API_URL = "http://localhost:8000";

const apiUrlInput = document.getElementById("apiUrl");
const saveUrlBtn = document.getElementById("saveUrlBtn");
const syncAllBtn = document.getElementById("syncAllBtn");
const portalListEl = document.getElementById("portalList");
const toastEl = document.getElementById("statusToast");

function showToast(msg, isError = false) {
  toastEl.textContent = msg;
  toastEl.className = isError ? "toast error" : "toast";
  setTimeout(() => {
    toastEl.className = "toast hidden";
  }, 4000);
}

function getApiBase() {
  return (apiUrlInput.value || DEFAULT_API_URL).replace(/\/+$/, "");
}

function toPlaywrightCookie(c) {
  let sameSite = "Lax";
  if (c.sameSite === "no_restriction") sameSite = "None";
  else if (c.sameSite === "strict") sameSite = "Strict";

  return {
    name: c.name,
    value: c.value,
    domain: c.domain,
    path: c.path || "/",
    expires: c.expirationDate ? Math.floor(c.expirationDate) : -1,
    httpOnly: Boolean(c.httpOnly),
    secure: Boolean(c.secure || sameSite === "None"),
    sameSite
  };
}

async function getPortalCookies(portal) {
  const cookies = await chrome.cookies.getAll({ domain: portal.domain });
  if (!cookies || cookies.length === 0) return { loggedIn: false, cookies: [] };

  const hasAuth = portal.authCookie
    ? cookies.some((c) => c.name === portal.authCookie && Boolean(c.value))
    : cookies.length >= 2;

  return {
    loggedIn: hasAuth,
    cookies: cookies.map(toPlaywrightCookie)
  };
}

async function syncPortal(portal, buttonEl) {
  const { loggedIn, cookies } = await getPortalCookies(portal);
  if (!loggedIn || cookies.length === 0) {
    chrome.tabs.create({ url: portal.loginUrl });
    showToast(`Opening ${portal.name} login tab — sign in and click Sync again.`);
    return false;
  }

  if (buttonEl) {
    buttonEl.disabled = true;
    buttonEl.textContent = "Syncing...";
  }

  try {
    const res = await fetch(`${getApiBase()}/api/v1/profile/platforms/connect`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        platform_key: portal.key,
        source: "extension",
        storage_state: { cookies, origins: [] }
      })
    });

    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }

    const data = await res.json();
    if (!data.success) {
      throw new Error(data.message || "Sync rejected");
    }

    if (buttonEl) {
      buttonEl.textContent = "Synced ✓";
      buttonEl.disabled = false;
    }
    showToast(`${portal.name} synced (${cookies.length} cookies saved).`);
    return true;
  } catch (err) {
    if (buttonEl) {
      buttonEl.textContent = "Retry";
      buttonEl.disabled = false;
    }
    showToast(`Failed to reach HuntFlow API: ${err.message}`, true);
    return false;
  }
}

async function renderPortals() {
  portalListEl.innerHTML = "";
  let anyLoggedIn = false;

  for (const portal of PORTALS) {
    const { loggedIn, cookies } = await getPortalCookies(portal);
    if (loggedIn) anyLoggedIn = true;

    const item = document.createElement("div");
    item.className = "portal-item";

    const info = document.createElement("div");
    info.className = "portal-info";

    const name = document.createElement("span");
    name.className = "portal-name";
    name.textContent = portal.name;

    const status = document.createElement("span");
    status.className = loggedIn ? "portal-status logged-in" : "portal-status";
    status.textContent = loggedIn
      ? `Active in Chrome (${cookies.length} cookies)`
      : "Not logged in — click to open login";

    info.appendChild(name);
    info.appendChild(status);

    const btn = document.createElement("button");
    btn.className = "btn-sync";
    btn.textContent = loggedIn ? "Sync" : "Login";
    btn.addEventListener("click", () => syncPortal(portal, btn));

    item.appendChild(info);
    item.appendChild(btn);
    portalListEl.appendChild(item);
  }

  syncAllBtn.disabled = !anyLoggedIn;
}

saveUrlBtn.addEventListener("click", async () => {
  const cleanUrl = getApiBase();
  await chrome.storage.local.set({ huntflowApiUrl: cleanUrl });
  apiUrlInput.value = cleanUrl;
  showToast("API URL saved.");
});

syncAllBtn.addEventListener("click", async () => {
  syncAllBtn.disabled = true;
  syncAllBtn.textContent = "Syncing...";
  let synced = 0;

  for (const portal of PORTALS) {
    const { loggedIn } = await getPortalCookies(portal);
    if (loggedIn) {
      const ok = await syncPortal(portal, null);
      if (ok) synced += 1;
    }
  }

  syncAllBtn.textContent = "Sync All Logged-In";
  syncAllBtn.disabled = false;
  showToast(`Synced ${synced} active portal session(s) to HuntFlow!`);
});

(async function init() {
  const stored = await chrome.storage.local.get(["huntflowApiUrl"]);
  apiUrlInput.value = stored.huntflowApiUrl || DEFAULT_API_URL;
  await renderPortals();
})();
