const DEFAULT_API_URL = "http://localhost:8000";

const apiUrlInput = document.getElementById("apiUrl");
const extTokenInput = document.getElementById("extToken");
const saveUrlBtn = document.getElementById("saveUrlBtn");
const syncAllBtn = document.getElementById("syncAllBtn");
const syncTabBtn = document.getElementById("syncTabBtn");
const fillFormBtn = document.getElementById("fillFormBtn");
const markAppliedBtn = document.getElementById("markAppliedBtn");
const portalListEl = document.getElementById("portalList");
const toastEl = document.getElementById("statusToast");
const serverStatusEl = document.getElementById("serverStatus");
const apiPillEl = document.getElementById("apiPill");
const apiPillTextEl = document.getElementById("apiPillText");
const activeTabLabelEl = document.getElementById("activeTabLabel");
const chromeCountEl = document.getElementById("chromeCount");
const serverCountEl = document.getElementById("serverCount");

let dynamicPortals = [];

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

function getExtToken() {
  return (extTokenInput.value || "").trim();
}

function authHeaders(extra = {}) {
  const token = getExtToken();
  return token ? { Authorization: `Bearer ${token}`, ...extra } : { ...extra };
}

function makePortalCode(name, key) {
  if (key === "linkedin") return "in";
  if (key === "naukri") return "NK";
  if (key === "indeed") return "id";
  if (key === "glassdoor") return "gd";
  if (key === "upwork") return "Up";
  return (name || key || "P").slice(0, 2).toUpperCase();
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

async function fetchDynamicPortals() {
  const token = getExtToken();
  if (!token) {
    serverStatusEl.textContent = "Paste your Extension Pairing Token from HuntFlow -> Portals.";
    serverStatusEl.style.color = "#f2b48d";
    apiPillEl.className = "api-pill offline";
    apiPillTextEl.textContent = "Unpaired";
    return [];
  }

  try {
    const res = await fetch(`${getApiBase()}/api/v1/profile/platforms`, {
      headers: authHeaders()
    });
    if (res.status === 401) {
      throw new Error("Invalid pairing token — copy fresh token from HuntFlow.");
    }
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const list = await res.json();
    serverStatusEl.textContent = `Connected · Loaded ${list.length} dynamic portals from catalog`;
    serverStatusEl.style.color = "#34d399";
    apiPillEl.className = "api-pill online";
    apiPillTextEl.textContent = "Connected";
    return Array.isArray(list) ? list : [];
  } catch (err) {
    serverStatusEl.textContent = `Cannot reach ${getApiBase()} (${err.message})`;
    serverStatusEl.style.color = "#f87171";
    apiPillEl.className = "api-pill offline";
    apiPillTextEl.textContent = "Offline";
    return [];
  }
}

async function updateActiveTabBanner(portals) {
  try {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    const url = (tabs && tabs[0] && tabs[0].url) || "";
    const matched = portals.find((p) => (p.domains || []).some((d) => url.includes(d)));
    if (matched) {
      activeTabLabelEl.textContent = matched.has_access
        ? `Detected ${matched.name} — ready to sync cookies + localStorage`
        : `${matched.name} (${matched.locked_reason || "Plan locked"})`;
      activeTabLabelEl.className = matched.has_access ? "active-tab-label matched" : "active-tab-label";
      syncTabBtn.disabled = !matched.has_access;
    } else {
      activeTabLabelEl.textContent = "Open a supported portal tab to capture storage";
      activeTabLabelEl.className = "active-tab-label";
      syncTabBtn.disabled = false;
    }
  } catch {
    activeTabLabelEl.textContent = "Open a supported portal tab to sync";
  }
}

async function getPortalCookies(portal) {
  const domains = portal.domains || [];
  if (domains.length === 0) {
    return { status: "none", cookies: [] };
  }
  const seen = new Map();
  for (const dom of domains) {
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

  const authNames = portal.auth_cookie_names || [];
  const hasKnownAuth = authNames.some((name) =>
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
    const matchesDomain = (portal.domains || []).some((d) => tab.url.includes(d));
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

async function extractActiveTabJobs(portal) {
  try {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    const tab = tabs && tabs[0];
    if (!tab || !tab.id || !tab.url) return [];
    const matchesDomain = (portal.domains || []).some((d) => tab.url.includes(d));
    if (!matchesDomain) return [];

    const results = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => {
        const out = [];
        const seen = new Set();
        const cardSelectors = [
          '[data-jk]',
          '[data-job-id]',
          '[data-occludable-job-id]',
          '[data-test="JobTile"]',
          '.srp-jobtuple-wrapper',
          'article.jobTuple',
          '.jobs-search__results-list li',
          '.job-card-container',
          '[class*="jobTuple"]',
          '[class*="JobCard"]',
          '[class*="jobCard"]',
          'article'
        ].join(',');

        for (const card of document.querySelectorAll(cardSelectors)) {
          if (out.length >= 20) break;
          const link = card.querySelector('a[href*="/job"], a[href*="/jobs/"], a[href*="viewjob"], a.title, h2 a, h3 a') || card.querySelector('a[href^="http"]');
          if (!link || !link.href) continue;
          const url = link.href.split('#')[0];
          if (seen.has(url) || /login|signin|signup/i.test(url)) continue;
          const titleEl = card.querySelector('h2, h3, .title, a.title, [class*="jobTitle"], [class*="title"]');
          const title = ((titleEl ? titleEl.innerText : '') || link.innerText || '').trim().split('\n')[0];
          if (!title || title.length < 3 || title.length > 180) continue;
          const compEl = card.querySelector('[class*="comp-name"], [class*="company"], [data-testid="company-name"], h4');
          const locEl = card.querySelector('[class*="loc"], [data-testid="text-location"], [class*="location"]');
          const dateEl = card.querySelector('time, [datetime], [class*="date"], [class*="posted"], [class*="age"]');
          seen.add(url);
          out.push({
            title,
            company: (compEl ? compEl.innerText : '').trim().split('\n')[0],
            location: (locEl ? locEl.innerText : '').trim().split('\n')[0],
            apply_url: url,
            posted_raw: dateEl ? (dateEl.getAttribute('datetime') || dateEl.innerText || '').trim() : ''
          });
        }
        return out;
      }
    });
    const res = results && results[0] && results[0].result;
    return Array.isArray(res) ? res : [];
  } catch {
    return [];
  }
}

async function syncPortal(portal, buttonEl) {
  if (portal.has_access === false) {
    showToast(portal.locked_reason || `${portal.name} is locked on your plan.`, true);
    return false;
  }

  const { status, cookies } = await getPortalCookies(portal);
  const origins = await extractTabLocalStorage(portal);
  const discoveredJobs = await extractActiveTabJobs(portal);

  if (status === "none" && origins.length === 0) {
    if (portal.login_url) chrome.tabs.create({ url: portal.login_url });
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
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        platform_key: portal.platform_key,
        source: "extension",
        storage_state: { cookies, origins },
        discovered_jobs: discoveredJobs
      })
    });

    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`);
    }
    if (!data.success) {
      throw new Error(data.message || "Sync rejected");
    }

    if (buttonEl) {
      buttonEl.textContent = "Synced";
      buttonEl.disabled = false;
    }
    const matchCount = Number(data.jobs_matched_count || 0);
    const toastMsg = data.discovery_message
      ? `${portal.name} synced · ${data.discovery_message}`
      : `${portal.name} synced (${cookies.length} cookies, ${matchCount} matches).`;
    showToast(toastMsg);
    await renderPortals();
    return true;
  } catch (err) {
    if (buttonEl) {
      buttonEl.textContent = "Retry";
      buttonEl.disabled = false;
    }
    showToast(`Sync failed: ${err.message}`, true);
    return false;
  }
}

async function renderPortals() {
  dynamicPortals = await fetchDynamicPortals();
  const sessionPortals = dynamicPortals.filter((p) => p.auth_type !== "public_ats");
  await updateActiveTabBanner(sessionPortals);

  portalListEl.innerHTML = "";
  let activeChromeCount = 0;
  let syncedServerCount = 0;

  if (sessionPortals.length === 0) {
    const emptyEl = document.createElement("div");
    emptyEl.className = "portal-item";
    emptyEl.textContent = getExtToken()
      ? "No session portals returned. Check HuntFlow API URL or account permissions."
      : "Pair extension: HuntFlow -> Portals -> Copy Token -> Paste above & Save.";
    emptyEl.style.fontSize = "11px";
    emptyEl.style.color = "#8a8fa6";
    portalListEl.appendChild(emptyEl);
    chromeCountEl.textContent = "0 in Chrome";
    serverCountEl.textContent = "0 synced";
    syncAllBtn.disabled = true;
    return;
  }

  for (const portal of sessionPortals) {
    const { status, cookies } = await getPortalCookies(portal);
    const hasAccess = portal.has_access !== false;
    if (hasAccess && status !== "none") activeChromeCount += 1;
    if (portal.is_connected) syncedServerCount += 1;

    const item = document.createElement("div");
    item.className = "portal-item";

    const left = document.createElement("div");
    left.className = "portal-left";

    const monogram = document.createElement("div");
    monogram.className =
      portal.is_connected || status === "authenticated"
        ? "portal-monogram active"
        : status === "cookies_present"
          ? "portal-monogram partial"
          : "portal-monogram";
    monogram.textContent = makePortalCode(portal.name, portal.platform_key);

    const info = document.createElement("div");
    info.className = "portal-info";

    const nameRow = document.createElement("div");
    nameRow.className = "portal-name-row";

    const name = document.createElement("span");
    name.className = "portal-name";
    name.textContent = portal.name;
    nameRow.appendChild(name);

    if (!hasAccess) {
      const lockTag = document.createElement("span");
      lockTag.className = "locked-tag";
      lockTag.textContent = `Tier ${portal.min_tier_level || 2}+`;
      nameRow.appendChild(lockTag);
    } else if (portal.is_connected) {
      const tag = document.createElement("span");
      tag.className = "server-tag";
      const mCount = Number(portal.matched_jobs_count || 0);
      tag.textContent = mCount > 0 ? `Synced · ${mCount} jobs` : "Synced";
      nameRow.appendChild(tag);
    }

    const statusEl = document.createElement("span");
    if (!hasAccess) {
      statusEl.className = "portal-status";
      statusEl.textContent = portal.locked_reason || "Locked by plan / feature flag";
    } else if (status === "authenticated") {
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

    if (!hasAccess) {
      const lockBtn = document.createElement("button");
      lockBtn.className = "btn-secondary btn-compact";
      lockBtn.textContent = "Locked";
      lockBtn.disabled = true;
      actions.appendChild(lockBtn);
    } else if (status !== "none") {
      const syncBtn = document.createElement("button");
      syncBtn.className = "btn-sync";
      syncBtn.textContent = portal.is_connected ? "Re-Sync" : "Sync";
      syncBtn.addEventListener("click", () => syncPortal(portal, syncBtn));
      actions.appendChild(syncBtn);
    } else {
      const loginBtn = document.createElement("button");
      loginBtn.className = "btn-secondary btn-compact";
      loginBtn.textContent = "Login";
      loginBtn.addEventListener("click", () => {
        if (portal.login_url) chrome.tabs.create({ url: portal.login_url });
      });
      actions.appendChild(loginBtn);
    }

    item.appendChild(left);
    item.appendChild(actions);
    portalListEl.appendChild(item);
  }

  chromeCountEl.textContent = `${activeChromeCount} in Chrome`;
  serverCountEl.textContent = `${syncedServerCount}/${sessionPortals.length} synced`;
  syncAllBtn.disabled = activeChromeCount === 0;
}

saveUrlBtn.addEventListener("click", async () => {
  const cleanUrl = getApiBase();
  const cleanToken = getExtToken();
  await chrome.storage.local.set({
    huntflowApiUrl: cleanUrl,
    huntflowExtToken: cleanToken
  });
  apiUrlInput.value = cleanUrl;
  extTokenInput.value = cleanToken;
  await renderPortals();
  showToast("Settings saved.");
});

extTokenInput.addEventListener("change", async () => {
  await chrome.storage.local.set({ huntflowExtToken: getExtToken() });
  await renderPortals();
});

syncTabBtn.addEventListener("click", async () => {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  const url = (tabs && tabs[0] && tabs[0].url) || "";
  const matched = dynamicPortals.find((p) => (p.domains || []).some((d) => url.includes(d)));
  if (!matched) {
    showToast("Open a supported unlocked portal tab first.", true);
    return;
  }
  await syncPortal(matched, syncTabBtn);
});

fillFormBtn.addEventListener("click", async () => {
  if (!getExtToken()) {
    showToast("Paste your Extension Pairing Token first.", true);
    return;
  }
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  const tab = tabs && tabs[0];
  if (!tab || !tab.id) {
    showToast("No active browser tab found.", true);
    return;
  }

  fillFormBtn.disabled = true;
  fillFormBtn.textContent = "Filling...";
  try {
    // 1. Collect form questions + full label context from active tab
    const scanRes = await chrome.scripting.executeScript({
      target: { tabId: tab.id, allFrames: true },
      func: () => {
        const findLabelText = (el) => {
          if (el.id) {
            const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
            if (lbl && lbl.innerText.trim()) return lbl.innerText.trim();
          }
          const labelledBy = el.getAttribute("aria-labelledby");
          if (labelledBy) {
            const txt = labelledBy
              .split(/\s+/)
              .map((id) => document.getElementById(id)?.innerText?.trim() || "")
              .filter(Boolean)
              .join(" ");
            if (txt) return txt;
          }
          let cur = el.parentElement;
          for (let depth = 0; depth < 4 && cur; depth++) {
            const lbl = cur.querySelector("label, legend, [class*='label'], [class*='question']");
            if (lbl && lbl.innerText.trim() && lbl.innerText.trim().length < 220) {
              return lbl.innerText.trim();
            }
            cur = cur.parentElement;
          }
          return el.getAttribute("aria-label") || el.getAttribute("placeholder") || el.getAttribute("name") || "";
        };

        const questions = [];
        const fields = document.querySelectorAll("input, textarea, select");
        let idx = 0;
        for (const el of fields) {
          const type = (el.getAttribute("type") || el.tagName).toLowerCase();
          if (["hidden", "submit", "button", "file", "checkbox", "radio", "search"].includes(type)) continue;
          const rect = el.getBoundingClientRect();
          if (rect.width === 0 && rect.height === 0) continue;

          const label = findLabelText(el).replace(/\s+/g, " ").trim();
          if (!label) continue;
          const qid = `q_${idx++}`;
          el.dataset.hfQid = qid;
          el.dataset.hfLabel = label.slice(0, 200);
          const options = el.tagName === "SELECT"
            ? Array.from(el.options).map((o) => (o.textContent || "").trim()).filter(Boolean)
            : null;
          questions.push({ id: qid, label: label.slice(0, 200), field_type: type, options });
        }
        const h1 = document.querySelector("h1")?.innerText?.trim() || "";
        const siteName = document.querySelector("meta[property='og:site_name']")?.getAttribute("content") || "";
        return { title: h1 || document.title || "", company: siteName, questions };
      }
    });

    const allQuestions = [];
    let pageTitle = tab.title || "";
    let pageCompany = "";
    for (const frameRes of scanRes || []) {
      if (frameRes && frameRes.result) {
        if (frameRes.result.title) pageTitle = frameRes.result.title;
        if (frameRes.result.company) pageCompany = frameRes.result.company;
        if (Array.isArray(frameRes.result.questions)) {
          allQuestions.push(...frameRes.result.questions);
        }
      }
    }

    const res = await fetch(`${getApiBase()}/api/v1/profile/autofill-payload`, {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        page_url: tab.url || "",
        title: pageTitle,
        company: pageCompany,
        questions: allQuestions
      })
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) {
      throw new Error(data.detail || `HTTP ${res.status}`);
    }

    // 2. Inject Master Profile + AI answers into active tab (and all frames)
    const fillRes = await chrome.scripting.executeScript({
      target: { tabId: tab.id, allFrames: true },
      args: [data.profile, data.answers || {}],
      func: (prof, answers) => {
        const setNativeVal = (el, val) => {
          if (val === undefined || val === null || val === "") return false;
          const proto = el.tagName === "TEXTAREA"
            ? window.HTMLTextAreaElement.prototype
            : el.tagName === "SELECT"
              ? window.HTMLSelectElement.prototype
              : window.HTMLInputElement.prototype;
          const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
          if (setter) setter.call(el, val);
          else el.value = val;
          el.dispatchEvent(new Event("input", { bubbles: true }));
          el.dispatchEvent(new Event("change", { bubbles: true }));
          return true;
        };

        let filled = 0;
        const directMappings = [
          [["first_name", "firstname", "first name", "given-name"], prof.first_name],
          [["last_name", "lastname", "last name", "family-name"], prof.last_name],
          [["email", "e-mail"], prof.email],
          [["phone", "mobile", "telephone"], prof.phone],
          [["linkedin"], prof.linkedin_url],
          [["github"], prof.github_url],
          [["portfolio", "personal website"], prof.portfolio_url]
        ];

        for (const el of document.querySelectorAll("input, textarea, select")) {
          const type = (el.getAttribute("type") || el.tagName).toLowerCase();
          if (["hidden", "submit", "button", "file", "checkbox", "radio", "search"].includes(type)) continue;
          if (el.value && el.tagName !== "SELECT") continue;

          const qid = el.dataset.hfQid;
          const labelText = (el.dataset.hfLabel || "").toLowerCase();
          const desc = [
            labelText,
            el.getAttribute("name") || "",
            el.getAttribute("id") || "",
            el.getAttribute("placeholder") || "",
            el.getAttribute("aria-label") || ""
          ].join(" ").toLowerCase();

          // Always prefer analyzed answer for screening questions; only use direct contact mapping for clear personal contact fields
          let matchedVal = (qid && answers[qid]) ? answers[qid] : "";
          if (!matchedVal) {
            for (const [keys, val] of directMappings) {
              if (keys.some((k) => desc.includes(k)) && val) {
                matchedVal = val;
                break;
              }
            }
          }
          if (!matchedVal && /^(full\s*name|your\s*name|candidate\s*name)$/i.test(labelText.replace(/\*/g, "").trim())) {
            matchedVal = prof.full_name || "";
          }
          if (matchedVal) {
            if (el.tagName === "SELECT") {
              const targetOpt = Array.from(el.options).find((o) => {
                const txt = (o.textContent || "").trim().toLowerCase();
                return txt && txt === matchedVal.toLowerCase();
              }) || Array.from(el.options).find((o) => {
                const txt = (o.textContent || "").trim().toLowerCase();
                return txt && !/^(select|choose|--|please)/i.test(txt) && txt.includes(matchedVal.toLowerCase());
              });
              if (targetOpt && setNativeVal(el, targetOpt.value)) filled += 1;
            } else if (setNativeVal(el, matchedVal)) {
              filled += 1;
            }
          }
        }
        return filled;
      }
    });

    const totalFilled = (fillRes || []).reduce((acc, item) => acc + (Number(item?.result) || 0), 0);
    showToast(`Auto-filled ${totalFilled} field(s) from Master Profile — review & click Submit.`);
  } catch (err) {
    showToast(`Auto-fill failed: ${err.message}`, true);
  } finally {
    fillFormBtn.disabled = false;
    fillFormBtn.textContent = "Auto-Fill Form";
  }
});

markAppliedBtn.addEventListener("click", async () => {
  if (!getExtToken()) {
    showToast("Paste your Extension Pairing Token first.", true);
    return;
  }
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  const tab = tabs && tabs[0];
  if (!tab || !tab.url) {
    showToast("No active tab URL found.", true);
    return;
  }
  markAppliedBtn.disabled = true;
  markAppliedBtn.textContent = "Saving...";
  try {
    const res = await fetch(`${getApiBase()}/api/v1/profile/record-browser-apply`, {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        apply_url: tab.url,
        title: (tab.title || "").split("|")[0].split("-")[0].trim() || "Submitted Application"
      })
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) {
      throw new Error(data.detail || `HTTP ${res.status}`);
    }
    showToast(data.message || "Logged as Applied in HuntFlow!");
  } catch (err) {
    showToast(`Failed: ${err.message}`, true);
  } finally {
    markAppliedBtn.disabled = false;
    markAppliedBtn.textContent = "Mark Applied";
  }
});

syncAllBtn.addEventListener("click", async () => {
  syncAllBtn.disabled = true;
  syncAllBtn.textContent = "Syncing...";
  let synced = 0;

  for (const portal of dynamicPortals.filter((p) => p.auth_type !== "public_ats" && p.has_access !== false)) {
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
  const stored = await chrome.storage.local.get(["huntflowApiUrl", "huntflowExtToken"]);
  apiUrlInput.value = stored.huntflowApiUrl || DEFAULT_API_URL;
  extTokenInput.value = stored.huntflowExtToken || "";
  await renderPortals();
})();
