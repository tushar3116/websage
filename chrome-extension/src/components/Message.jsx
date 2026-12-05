import React, { useState } from "react";

export default function Message({ message }) {
  const [showSources, setShowSources] = useState(false);
  const isUser = message.role === "user";
  const sources = message.sources || [];

  return (
    <div className={`message-row ${isUser ? "message-user" : "message-assistant"}`}>
      <div className="message-bubble">
        <div className="message-meta">
          <span>{isUser ? "You" : "WebSage"}</span>
        </div>
        <div className="message-content">{message.content}</div>

        {!isUser && sources.length > 0 && (
          <div className="message-sources">
            <button
              type="button"
              className="sources-toggle"
              onClick={() => setShowSources((prev) => !prev)}
            >
              {showSources
                ? `Hide sources (${sources.length})`
                : `View sources (${sources.length})`}
            </button>

            {showSources && (
              <ul className="sources-list">
                {sources.map((src, idx) => (
                  <li key={`${src.url}-${src.chunk_index}-${idx}`} className="source-card">
                    <div className="source-header">
                      <a
                        href={src.url}
                        target="_blank"
                        rel="noreferrer"
                        className="source-title"
                      >
                        {src.title || src.url}
                      </a>
                      <span className="source-chunk">Chunk #{src.chunk_index + 1}</span>
                    </div>
                    <p className="source-snippet">{src.snippet}</p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
