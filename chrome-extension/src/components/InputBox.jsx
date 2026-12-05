import React, { useState } from "react";

const QUICK_PROMPTS = [
  "What are the main takeaways?",
  "Explain the key concepts simply",
  "List important facts or steps",
];

export default function InputBox({ onSend, isLoading, isIndexing }) {
  const [text, setText] = useState("");
  const busy = isLoading || isIndexing;

  function handleSubmit(event) {
    event.preventDefault();
    const trimmed = text.trim();
    if (!trimmed || busy) {
      return;
    }
    onSend(trimmed);
    setText("");
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSubmit(event);
    }
  }

  return (
    <div className="input-container">
      <div className="quick-prompts">
        {QUICK_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            className="quick-chip"
            disabled={busy}
            onClick={() => onSend(prompt)}
          >
            {prompt}
          </button>
        ))}
      </div>

      <form className="input-form" onSubmit={handleSubmit}>
        <textarea
          rows={2}
          className="chat-textarea"
          placeholder={
            isIndexing
              ? "Indexing active webpage..."
              : "Ask anything about this webpage..."
          }
          value={text}
          disabled={busy}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
        />
        <button
          type="submit"
          className="send-btn"
          disabled={busy || !text.trim()}
        >
          {busy ? "..." : "Ask"}
        </button>
      </form>
    </div>
  );
}
