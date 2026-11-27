const DEFAULT_PORTALS = [
  {
    key: "linkedin",
    name: "LinkedIn",
    code: "in",
    domains: ["linkedin.com"],
    authCookies: ["li_at"],
    loginUrl: "https://www.linkedin.com/login"
  },
  {
    key: "naukri",
    name: "Naukri",
    code: "NK",
    domains: ["naukri.com", "my.naukri.com"],
    authCookies: ["nauk_at", "nauk_rt", "nauk_acc", "NK_AT", "MYNAUKRI", "nauk_sid", "PHPSESSID"],
    loginUrl: "https://www.naukri.com/nlogin/login"
  },
  {
    key: "indeed",
    name: "Indeed",
    code: "id",
    domains: ["indeed.com", "indeed.co.in"],
    authCookies: ["SURF", "SHARED_SESSION", "SH_SESS", "PPID", "CTK"],
    loginUrl: "https://secure.indeed.com/auth"
  },
  {
    key: "glassdoor",
    name: "Glassdoor",
    code: "gd",
    domains: ["glassdoor.com", "glassdoor.co.in"],
    authCookies: ["gdId", "GSESSIONID", "cass"],
    loginUrl: "https://www.glassdoor.com/profile/login_input.htm"
  },
  {
    key: "upwork",
    name: "Upwork",
    code: "Up",
    domains: ["upwork.com"],
    authCookies: ["oauth2_global_js_token", "master_access_token", "user_uid"],
    loginUrl: "https://www.upwork.com/ab/account-security/login"
  },
  {
    key: "jobright",
    name: "Jobright",
    code: "JR",
    domains: ["jobright.ai"],
    authCookies: ["session", "token", "access_token"],
    loginUrl: "https://jobright.ai/"
  },
  {
    key: "monster",
    name: "Monster",
    code: "Mo",
    domains: ["monster.com", "foundit.in"],
    authCookies: ["session", "token"],
    loginUrl: "https://www.monster.com/"
  },
  {
    key: "workindia",
    name: "WorkIndia",
    code: "WI",
    domains: ["workindia.in"],
    authCookies: ["session", "token"],
    loginUrl: "https://www.workindia.in/"
  }
];

const DEFAULT_API_URL = "http://localhost:8000";

const apiUrlInput = document.getElementById("apiUrl");
const saveUrlBtn = document.getElementById("saveUrlBtn");
const syncAllBtn = document.getElementById("syncAllBtn");
const syncTabBtn = document.getElementById("syncTabBtn");
const portalListEl = document.getElementById("portalList");
const toastEl = document.getElementById("statusToast");
const serverStatusEl = document.getElementById("serverStatus");
const apiPillEl = document.getElementById("apiPill");
const apiPillTextEl = document.getElementById("apiPillText");
const activeTabLabelEl = document.getElementById("activeTabLabel");
const chromeCountEl = document.getElementById("chromeCount");
const serverCountEl = document.getElementById("serverCount");

function showToast(msg, isError = false) {
  toastEl.textContent = msg;
  toastEl.className = isError ? "toast error" : "toast";
  setTimeout(() => {
    toastEl.className = "toast hidden";
  }, 4500);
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

async function fetchServerPlatforms() {
  try {
    const res = await fetch(`${getApiBase()}/api/v1/profile/platforms`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const list = await res.json();
    serverStatusEl.textContent = "Connected to HuntFlow backend";
    serverStatusEl.style.color = "#34d399";
    apiPillEl.className = "api-pill online";
    apiPillTextEl.textContent = "Connected";
    const map = {};
    for (const p of list) {
      map[p.platform_key] = p;
    }
    return map;
  } catch (err) {
    serverStatusEl.textContent = `Cannot reach ${getApiBase()} (${err.message})`;
    serverStatusEl.style.color = "#f87171";
    apiPillEl.className = "api-pill offline";
    apiPillTextEl.textContent = "Offline";
    return {};
  }
}

async function updateActiveTabBanner() {
  try {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    const url = (tabs && tabs[0] && tabs[0].url) || "";
    const matched = DEFAULT_PORTALS.find((p) => p.domains.some((d) => url.includes(d)));
    if (matched) {
      activeTabLabelEl.textContent = `Detected ${matched.name} — ready to sync cookies + localStorage`;
      activeTabLabelEl.className = "active-tab-label matched";
      syncTabBtn.disabled = false;
    } else {
      activeTabLabelEl.textContent = "Open LinkedIn, Naukri, Indeed, etc. to capture tab storage";
      activeTabLabelEl.className = "active-tab-label";
      syncTabBtn.disabled = false;
    }
  } catch {
    activeTabLabelEl.textContent = "Open a supported portal tab to sync";
  }
}

async function getPortalCookies(portal) {
  const seen = new Map();
  for (const dom of portal.domains) {
    const list = await chrome.cookies.getAll({ domain: dom });
    for (const c of list || []) {
      const id = `${c.domain}|${c.name}|${c.path}`;
      if (!seen.has(id)) seen.set(id, c);
    }
  }
  const cookies = Array.from(seen.values());
  if (cookies.length === 0) {
    return { status: "none", cookies: [] };
  }

  const hasKnownAuth = portal.authCookies.some((name) =>
    cookies.some((c) => c.name.toLowerCase() === name.toLowerCase() && Boolean(c.value))
  );
  const hasLikelyAuthToken = cookies.some(
    (c) => /(auth|token|sess|jwt|sid|user)/i.test(c.name) && String(c.value || "").length > 10
  );

  return {
    status: hasKnownAuth || hasLikelyAuthToken ? "authenticated" : "cookies_present",
    cookies: cookies.map(toPlaywrightCookie)
  };
}

async function extractTabLocalStorage(portal) {
  try {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    const tab = tabs && tabs[0];
    if (!tab || !tab.id || !tab.url) return [];
    const matchesDomain = portal.domains.some((d) => tab.url.includes(d));
    if (!matchesDomain) return [];

    const results = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => {
        const items = [];
        for (let i = 0; i < window.localStorage.length; i++) {
          const k = window.localStorage.key(i);
          if (k) items.push({ name: k, value: window.localStorage.getItem(k) || "" });
        }
        return { origin: window.location.origin, localStorage: items };
      }
    });
    const res = results && results[0] && results[0].result;
    return res && res.localStorage && res.localStorage.length ? [res] : [];
  } catch {
    return [];
  }
}

async function syncPortal(portal, buttonEl) {
  const { status, cookies } = await getPortalCookies(portal);
  const origins = await extractTabLocalStorage(portal);

  if (status === "none" && origins.length === 0) {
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
        storage_state: { cookies, origins }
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
      buttonEl.textContent = "Synced";
      buttonEl.disabled = false;
    }
    showToast(`${portal.name} synced (${cookies.length} cookies${origins.length ? " + localStorage" : ""}).`);
    await renderPortals();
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
  const [serverMap] = await Promise.all([
    fetchServerPlatforms(),
    updateActiveTabBanner()
  ]);

  portalListEl.innerHTML = "";
  let activeChromeCount = 0;
  let syncedServerCount = 0;

  for (const portal of DEFAULT_PORTALS) {
    const { status, cookies } = await getPortalCookies(portal);
    if (status !== "none") activeChromeCount += 1;

    const serverInfo = serverMap[portal.key];
    const isServerConnected = Boolean(serverInfo && serverInfo.is_connected);
    if (isServerConnected) syncedServerCount += 1;

    const item = document.createElement("div");
    item.className = "portal-item";

    const left = document.createElement("div");
    left.className = "portal-left";

    const monogram = document.createElement("div");
    monogram.className =
      status === "authenticated" || isServerConnected
        ? "portal-monogram active"
        : status === "cookies_present"
          ? "portal-monogram partial"
          : "portal-monogram";
    monogram.textContent = portal.code;

    const info = document.createElement("div");
    info.className = "portal-info";

    const nameRow = document.createElement("div");
    nameRow.className = "portal-name-row";

    const name = document.createElement("span");
    name.className = "portal-name";
    name.textContent = portal.name;
    nameRow.appendChild(name);

    if (isServerConnected) {
      const tag = document.createElement("span");
      tag.className = "server-tag";
      tag.textContent = "Synced";
      nameRow.appendChild(tag);
    }

    const statusEl = document.createElement("span");
    if (status === "authenticated") {
      statusEl.className = "portal-status logged-in";
      statusEl.textContent = `Logged in · ${cookies.length} cookies`;
    } else if (status === "cookies_present") {
      statusEl.className = "portal-status partial";
      statusEl.textContent = `${cookies.length} session cookies ready`;
    } else {
      statusEl.className = "portal-status";
      statusEl.textContent = "Not logged in Chrome";
    }

    info.appendChild(nameRow);
    info.appendChild(statusEl);
    left.appendChild(monogram);
    left.appendChild(info);

    const actions = document.createElement("div");
    actions.className = "portal-actions";

    if (status !== "none") {
      const syncBtn = document.createElement("button");
      syncBtn.className = "btn-sync";
      syncBtn.textContent = isServerConnected ? "Re-Sync" : "Sync";
      syncBtn.addEventListener("click", () => syncPortal(portal, syncBtn));
      actions.appendChild(syncBtn);
    } else {
      const loginBtn = document.createElement("button");
      loginBtn.className = "btn-secondary btn-compact";
      loginBtn.textContent = "Login";
      loginBtn.addEventListener("click", () => chrome.tabs.create({ url: portal.loginUrl }));
      actions.appendChild(loginBtn);
    }

    item.appendChild(left);
    item.appendChild(actions);
    portalListEl.appendChild(item);
  }

  chromeCountEl.textContent = `${activeChromeCount} in Chrome`;
  serverCountEl.textContent = `${syncedServerCount}/${DEFAULT_PORTALS.length} synced`;
  syncAllBtn.disabled = activeChromeCount === 0;
}

saveUrlBtn.addEventListener("click", async () => {
  const cleanUrl = getApiBase();
  await chrome.storage.local.set({ huntflowApiUrl: cleanUrl });
  apiUrlInput.value = cleanUrl;
  await renderPortals();
  showToast("API URL saved.");
});

syncTabBtn.addEventListener("click", async () => {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  const url = (tabs && tabs[0] && tabs[0].url) || "";
  const matched = DEFAULT_PORTALS.find((p) => p.domains.some((d) => url.includes(d)));
  if (!matched) {
    showToast("Open a supported job portal tab (LinkedIn, Naukri, Indeed, etc.) first.", true);
    return;
  }
  await syncPortal(matched, syncTabBtn);
});

syncAllBtn.addEventListener("click", async () => {
  syncAllBtn.disabled = true;
  syncAllBtn.textContent = "Syncing...";
  let synced = 0;

  for (const portal of DEFAULT_PORTALS) {
    const { status } = await getPortalCookies(portal);
    if (status !== "none") {
      const ok = await syncPortal(portal, null);
      if (ok) synced += 1;
    }
  }

  syncAllBtn.textContent = "Sync All Active";
  syncAllBtn.disabled = false;
  showToast(`Synced ${synced} portal session(s) to HuntFlow.`);
});

(async function init() {
  const stored = await chrome.storage.local.get(["huntflowApiUrl"]);
  apiUrlInput.value = stored.huntflowApiUrl || DEFAULT_API_URL;
  await renderPortals();
})();
