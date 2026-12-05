/* WebSage Manifest V3 Background Service Worker */

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type !== "GET_ACTIVE_TAB_CONTENT") {
    return false;
  }

  (async () => {
    try {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      if (!tab?.id || !tab.url) {
        sendResponse({ ok: false, error: "No active browser tab found." });
        return;
      }

      if (!/^https?:\/\//i.test(tab.url)) {
        sendResponse({
          ok: false,
          error: "WebSage can only extract content from http:// or https:// webpages.",
        });
        return;
      }

      try {
        const extracted = await chrome.tabs.sendMessage(tab.id, {
          type: "EXTRACT_WEBPAGE",
        });
        sendResponse({ ok: true, data: extracted });
        return;
      } catch (_firstAttemptErr) {
        await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          files: ["content.js"],
        });
        const extracted = await chrome.tabs.sendMessage(tab.id, {
          type: "EXTRACT_WEBPAGE",
        });
        sendResponse({ ok: true, data: extracted });
      }
    } catch (error) {
      sendResponse({
        ok: false,
        error: error?.message || "Failed to extract webpage content.",
      });
    }
  })();

  return true;
});
