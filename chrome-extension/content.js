/* WebSage Content Script – Extracts clean webpage text, headings, and metadata */

(() => {
  if (window.__websageContentScriptLoaded) {
    return;
  }
  window.__websageContentScriptLoaded = true;

  const NOISE_SELECTOR =
    "script, style, noscript, svg, iframe, nav, footer, aside, form, [aria-hidden='true']";

  function normalizeText(text) {
    return (text || "")
      .replace(/\r\n/g, "\n")
      .replace(/[ \t]+\n/g, "\n")
      .replace(/\n{3,}/g, "\n\n")
      .replace(/[ \t]{2,}/g, " ")
      .trim();
  }

  function extractWebpageContent() {
    const root =
      document.querySelector("main") ||
      document.querySelector("article") ||
      document.querySelector("[role='main']") ||
      document.body;

    if (!root) {
      return {
        url: window.location.href,
        title: document.title || window.location.href,
        headings: [],
        content: "",
      };
    }

    const clone = root.cloneNode(true);
    clone.querySelectorAll(NOISE_SELECTOR).forEach((el) => el.remove());

    const headingSet = new Set();
    const headings = [];
    clone.querySelectorAll("h1, h2, h3, h4").forEach((el) => {
      const text = normalizeText(el.innerText || el.textContent);
      if (text && !headingSet.has(text)) {
        headingSet.add(text);
        headings.push(text);
      }
    });

    const rawText = clone.innerText || clone.textContent || "";
    const content = normalizeText(rawText);

    return {
      url: window.location.href,
      title: (document.title || window.location.href).trim(),
      headings: headings.slice(0, 40),
      content,
    };
  }

  chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    if (message?.type === "EXTRACT_WEBPAGE") {
      sendResponse(extractWebpageContent());
    }
    return false;
  });
})();
