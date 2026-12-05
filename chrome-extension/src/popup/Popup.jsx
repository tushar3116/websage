import React, { useEffect, useState } from "react";
import ChatWindow from "../components/ChatWindow";
import Summary from "../components/Summary";
import {
  askQuestion,
  clearChatSession,
  deleteSource,
  extractActiveTabContent,
  getApiBaseUrl,
  ingestWebpage,
  isExtensionEnvironment,
  listSources,
  runLearningAssistant,
  setApiBaseUrl,
  summarizeWebpage,
} from "../services/api";

const COLLECTION_ID = "default";
const LEARNING_MODES = [
  { id: "mcq", label: "MCQs" },
  { id: "interview", label: "Interview Qs" },
  { id: "explain", label: "Explain Simply" },
  { id: "notes", label: "Revision Notes" },
];

export default function Popup() {
  const [activeTab, setActiveTab] = useState("chat");
  const [sources, setSources] = useState([]);
  const [currentUrl, setCurrentUrl] = useState(null);
  const [currentTitle, setCurrentTitle] = useState("");
  const [scope, setScope] = useState("current"); // "current" | "all"
  const [sessionId, setSessionId] = useState(() => `session-${Date.now()}`);

  const [messages, setMessages] = useState([]);
  const [summaryData, setSummaryData] = useState(null);
  const [learningMode, setLearningMode] = useState("mcq");
  const [learningTopic, setLearningTopic] = useState("");
  const [learningOutput, setLearningOutput] = useState("");

  const [manualUrl, setManualUrl] = useState("");
  const [apiUrlInput, setApiUrlInput] = useState(() => getApiBaseUrl());

  const [isIndexing, setIsIndexing] = useState(false);
  const [isChatLoading, setIsChatLoading] = useState(false);
  const [isSummaryLoading, setIsSummaryLoading] = useState(false);
  const [isLearningLoading, setIsLearningLoading] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");

  async function refreshSources(preferUrl = null) {
    try {
      const data = await listSources(COLLECTION_ID);
      const list = data.sources || [];
      setSources(list);
      if (!preferUrl && !currentUrl && list.length > 0) {
        setCurrentUrl(list[0].url);
        setCurrentTitle(list[0].title);
      }
      return list;
    } catch {
      return [];
    }
  }

  useEffect(() => {
    if (isExtensionEnvironment() && chrome.tabs?.query) {
      chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
        const tab = tabs?.[0];
        if (tab?.url && /^https?:\/\//i.test(tab.url)) {
          setCurrentUrl(tab.url);
          setCurrentTitle(tab.title || tab.url);
          refreshSources(tab.url);
        } else {
          refreshSources();
        }
      });
    } else {
      refreshSources();
    }
  }, []);

  const filterUrl = scope === "current" ? currentUrl : null;
  const hasIndexedSources =
    scope === "all"
      ? sources.length > 0
      : Boolean(currentUrl && sources.some((s) => s.url === currentUrl));

  async function indexActivePageInternal() {
    const extracted = await extractActiveTabContent();
    const result = await ingestWebpage({
      url: extracted.url,
      title: extracted.title,
      content: extracted.content,
      headings: extracted.headings || [],
      collection_id: COLLECTION_ID,
      replace_existing: true,
    });
    setCurrentUrl(result.url);
    setCurrentTitle(result.title);
    setStatusMessage(
      `Indexed "${result.title}" (${result.chunks_created} chunks).`
    );
    await refreshSources(result.url);
    return result;
  }

  async function handleIndexActivePage() {
    setErrorMessage("");
    setStatusMessage("");
    setIsIndexing(true);
    try {
      await indexActivePageInternal();
    } catch (err) {
      setErrorMessage(err.message || "Failed to index active page.");
    } finally {
      setIsIndexing(false);
    }
  }

  async function handleIngestUrl(event) {
    event.preventDefault();
    const targetUrl = manualUrl.trim();
    if (!targetUrl) {
      return;
    }
    setErrorMessage("");
    setStatusMessage("");
    setIsIndexing(true);
    try {
      const result = await ingestWebpage({
        url: targetUrl,
        collection_id: COLLECTION_ID,
        replace_existing: true,
        fetch_if_empty: true,
      });
      setCurrentUrl(result.url);
      setCurrentTitle(result.title);
      setManualUrl("");
      setStatusMessage(
        `Added "${result.title}" (${result.chunks_created} chunks).`
      );
      await refreshSources();
    } catch (err) {
      setErrorMessage(err.message || "Failed to fetch and index URL.");
    } finally {
      setIsIndexing(false);
    }
  }

  async function handleSendMessage(question) {
    setErrorMessage("");
    const userMsg = { id: `u-${Date.now()}`, role: "user", content: question };
    setMessages((prev) => [...prev, userMsg]);
    setIsChatLoading(true);
    try {
      let targetFilterUrl = filterUrl;
      if (!hasIndexedSources) {
        if (isExtensionEnvironment()) {
          setIsIndexing(true);
          const indexed = await indexActivePageInternal();
          setIsIndexing(false);
          if (scope === "current") {
            targetFilterUrl = indexed.url;
          }
        } else {
          throw new Error("Please add a URL in the Sources tab first.");
        }
      }

      const res = await askQuestion({
        question,
        session_id: sessionId,
        collection_id: COLLECTION_ID,
        filter_url: targetFilterUrl,
        top_k: 5,
      });
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: res.answer,
          sources: res.sources || [],
        },
      ]);
    } catch (err) {
      setErrorMessage(err.message || "Chat request failed.");
    } finally {
      setIsIndexing(false);
      setIsChatLoading(false);
    }
  }

  async function handleClearChat() {
    try {
      await clearChatSession(sessionId);
    } catch {
      // Ignore network errors on clear
    }
    setMessages([]);
    setSessionId(`session-${Date.now()}`);
  }

  async function handleGenerateSummary(detailLevel) {
    setErrorMessage("");
    setIsSummaryLoading(true);
    try {
      const data = await summarizeWebpage({
        detail_level: detailLevel,
        collection_id: COLLECTION_ID,
        filter_url: filterUrl,
      });
      setSummaryData(data);
    } catch (err) {
      setErrorMessage(err.message || "Failed to generate summary.");
    } finally {
      setIsSummaryLoading(false);
    }
  }

  async function handleRunLearning() {
    setErrorMessage("");
    setIsLearningLoading(true);
    try {
      const data = await runLearningAssistant({
        mode: learningMode,
        topic: learningTopic.trim() || null,
        count: 5,
        collection_id: COLLECTION_ID,
        filter_url: filterUrl,
      });
      setLearningOutput(data.content);
    } catch (err) {
      setErrorMessage(err.message || "Learning assistant failed.");
    } finally {
      setIsLearningLoading(false);
    }
  }

  async function handleRemoveSource(url = null) {
    setErrorMessage("");
    try {
      await deleteSource(COLLECTION_ID, url);
      if (url === null || url === currentUrl) {
        setCurrentUrl(null);
        setCurrentTitle("");
      }
      await refreshSources();
      setStatusMessage(url ? "Removed webpage from knowledge base." : "Cleared all sources.");
    } catch (err) {
      setErrorMessage(err.message || "Failed to delete source.");
    }
  }

  function handleSaveApiUrl(event) {
    event.preventDefault();
    const saved = setApiBaseUrl(apiUrlInput);
    setApiUrlInput(saved);
    setStatusMessage(`Backend URL updated to ${saved}`);
    refreshSources();
  }

  return (
    <div className="websage-shell">
      <header className="websage-header">
        <div className="brand-row">
          <div className="brand-badge">W</div>
          <div>
            <h1>WebSage</h1>
            <p className="brand-sub">AI Web Research Assistant</p>
          </div>
          {isExtensionEnvironment() && (
            <button
              type="button"
              className="primary-btn compact-btn"
              disabled={isIndexing}
              onClick={handleIndexActivePage}
            >
              {isIndexing ? "Indexing..." : "Index Active Page"}
            </button>
          )}
        </div>

        <div className="scope-bar">
          <span className="active-page-pill" title={currentUrl || "No page selected"}>
            {currentTitle || "No active webpage indexed"}
          </span>
          <div className="scope-toggle">
            <button
              type="button"
              className={scope === "current" ? "scope-active" : ""}
              onClick={() => setScope("current")}
            >
              Page
            </button>
            <button
              type="button"
              className={scope === "all" ? "scope-active" : ""}
              onClick={() => setScope("all")}
            >
              All ({sources.length})
            </button>
          </div>
        </div>
      </header>

      {(statusMessage || errorMessage) && (
        <div className={`banner ${errorMessage ? "banner-error" : "banner-ok"}`}>
          <span>{errorMessage || statusMessage}</span>
          <button
            type="button"
            className="banner-close"
            onClick={() => {
              setErrorMessage("");
              setStatusMessage("");
            }}
          >
            x
          </button>
        </div>
      )}

      <nav className="tabs-nav">
        {[
          { id: "chat", label: "Chat" },
          { id: "summary", label: "Summary" },
          { id: "learn", label: "Learn" },
          { id: "sources", label: `Sources (${sources.length})` },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={`tab-btn ${activeTab === tab.id ? "tab-active" : ""}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      <main className="tab-content">
        {activeTab === "chat" && (
          <ChatWindow
            messages={messages}
            onSendMessage={handleSendMessage}
            onClearChat={handleClearChat}
            isLoading={isChatLoading}
            isIndexing={isIndexing}
            hasIndexedSources={hasIndexedSources}
          />
        )}

        {activeTab === "summary" && (
          <Summary
            summaryData={summaryData}
            onGenerateSummary={handleGenerateSummary}
            isLoading={isSummaryLoading}
            hasIndexedSources={hasIndexedSources}
          />
        )}

        {activeTab === "learn" && (
          <div className="panel-scroll">
            <div className="mode-grid">
              {LEARNING_MODES.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  className={`mode-btn ${learningMode === m.id ? "mode-active" : ""}`}
                  onClick={() => setLearningMode(m.id)}
                >
                  {m.label}
                </button>
              ))}
            </div>

            <div className="controls-row">
              <input
                type="text"
                className="text-input"
                placeholder="Optional focus topic..."
                value={learningTopic}
                onChange={(e) => setLearningTopic(e.target.value)}
              />
              <button
                type="button"
                className="primary-btn"
                disabled={!hasIndexedSources || isLearningLoading}
                onClick={handleRunLearning}
              >
                {isLearningLoading ? "Generating..." : "Generate"}
              </button>
            </div>

            {learningOutput ? (
              <div className="card learning-output">{learningOutput}</div>
            ) : (
              <div className="empty-state">
                <h4>AI Learning Assistant</h4>
                <p>
                  Create practice MCQs, interview questions, simplified explanations, or
                  revision notes from your indexed webpage(s).
                </p>
              </div>
            )}
          </div>
        )}

        {activeTab === "sources" && (
          <div className="panel-scroll">
            <form className="controls-row" onSubmit={handleIngestUrl}>
              <input
                type="url"
                className="text-input"
                placeholder="https://example.com/article"
                value={manualUrl}
                onChange={(e) => setManualUrl(e.target.value)}
                required
              />
              <button type="submit" className="primary-btn" disabled={isIndexing}>
                {isIndexing ? "Adding..." : "Add URL"}
              </button>
            </form>

            <div className="sources-header-row">
              <span>Multi-Document Knowledge Base</span>
              {sources.length > 0 && (
                <button
                  type="button"
                  className="text-btn danger-text"
                  onClick={() => handleRemoveSource(null)}
                >
                  Clear all
                </button>
              )}
            </div>

            {sources.length === 0 ? (
              <div className="empty-state">
                <h4>No sources indexed yet</h4>
                <p>
                  Index the active browser tab or add multiple URLs above to build a
                  combined RAG knowledge base.
                </p>
              </div>
            ) : (
              <ul className="kb-list">
                {sources.map((src) => (
                  <li key={src.url} className="card kb-item">
                    <div className="kb-item-info">
                      <button
                        type="button"
                        className="kb-title-btn"
                        onClick={() => {
                          setCurrentUrl(src.url);
                          setCurrentTitle(src.title);
                          setScope("current");
                        }}
                      >
                        {src.title}
                      </button>
                      <span className="kb-meta">
                        {src.chunks} chunks • {src.url}
                      </span>
                    </div>
                    <button
                      type="button"
                      className="text-btn danger-text"
                      onClick={() => handleRemoveSource(src.url)}
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ul>
            )}

            <form className="card settings-card" onSubmit={handleSaveApiUrl}>
              <label className="settings-label" htmlFor="api-url-input">
                FastAPI Backend URL
              </label>
              <div className="controls-row">
                <input
                  id="api-url-input"
                  type="url"
                  className="text-input"
                  value={apiUrlInput}
                  onChange={(e) => setApiUrlInput(e.target.value)}
                />
                <button type="submit" className="secondary-btn">
                  Save
                </button>
              </div>
            </form>
          </div>
        )}
      </main>
    </div>
  );
}
