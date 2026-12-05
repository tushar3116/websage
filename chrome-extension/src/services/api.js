const DEFAULT_API_BASE_URL = "http://localhost:8000";
const STORAGE_KEY_API_URL = "websage_api_base_url";

export function getApiBaseUrl() {
  try {
    return localStorage.getItem(STORAGE_KEY_API_URL) || DEFAULT_API_BASE_URL;
  } catch {
    return DEFAULT_API_BASE_URL;
  }
}

export function setApiBaseUrl(url) {
  const normalized = (url || DEFAULT_API_BASE_URL).trim().replace(/\/+$/, "");
  try {
    localStorage.setItem(STORAGE_KEY_API_URL, normalized);
  } catch {
    // Ignore storage errors in restricted contexts
  }
  return normalized;
}

async function request(path, options = {}) {
  const baseUrl = getApiBaseUrl();
  const response = await fetch(`${baseUrl}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `Request failed (${response.status})`);
  }
  return data;
}

export function isExtensionEnvironment() {
  return (
    typeof chrome !== "undefined" &&
    Boolean(chrome.runtime?.id) &&
    typeof chrome.runtime.sendMessage === "function"
  );
}

export function extractActiveTabContent() {
  return new Promise((resolve, reject) => {
    if (!isExtensionEnvironment()) {
      reject(
        new Error(
          "Not running inside Chrome Extension popup. Enter a URL below to ingest it directly."
        )
      );
      return;
    }

    chrome.runtime.sendMessage({ type: "GET_ACTIVE_TAB_CONTENT" }, (response) => {
      if (chrome.runtime.lastError) {
        reject(new Error(chrome.runtime.lastError.message));
        return;
      }
      if (!response?.ok) {
        reject(new Error(response?.error || "Failed to read active tab."));
        return;
      }
      resolve(response.data);
    });
  });
}

export function checkHealth() {
  return request("/health", { method: "GET" });
}

export function ingestWebpage(payload) {
  return request("/api/webpage/ingest", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listSources(collectionId = "default") {
  const params = new URLSearchParams({ collection_id: collectionId });
  return request(`/api/webpage/sources?${params.toString()}`, { method: "GET" });
}

export function deleteSource(collectionId = "default", url = null) {
  const params = new URLSearchParams({ collection_id: collectionId });
  if (url) {
    params.set("url", url);
  }
  return request(`/api/webpage/sources?${params.toString()}`, {
    method: "DELETE",
  });
}

export function askQuestion(payload) {
  return request("/api/chat", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function clearChatSession(sessionId = "default") {
  return request("/api/chat/clear", {
    method: "POST",
    body: JSON.stringify({ session_id: sessionId }),
  });
}

export function summarizeWebpage(payload) {
  return request("/api/summarize", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function runLearningAssistant(payload) {
  return request("/api/chat/learning-assistant", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
