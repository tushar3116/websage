import React, { useEffect, useRef } from "react";
import InputBox from "./InputBox";
import Message from "./Message";

export default function ChatWindow({
  messages,
  onSendMessage,
  onClearChat,
  isLoading,
  isIndexing,
  hasIndexedSources,
}) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  return (
    <div className="chat-window">
      <div className="chat-toolbar">
        <span className="toolbar-hint">
          {isIndexing
            ? "Indexing webpage..."
            : hasIndexedSources
              ? "Conversational RAG ready"
              : "Type a question to auto-index & ask"}
        </span>
        {messages.length > 0 && (
          <button type="button" className="text-btn" onClick={onClearChat}>
            Clear chat
          </button>
        )}
      </div>

      <div className="messages-list">
        {messages.length === 0 ? (
          <div className="empty-state">
            <h4>Ask questions about any webpage</h4>
            <p>
              WebSage chunks webpage content into vector embeddings and retrieves the most
              relevant context with source citations.
            </p>
          </div>
        ) : (
          messages.map((msg) => <Message key={msg.id} message={msg} />)
        )}

        {isLoading && (
          <div className="message-row message-assistant">
            <div className="message-bubble loading-bubble">Thinking...</div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <InputBox
        onSend={onSendMessage}
        isLoading={isLoading}
        isIndexing={isIndexing}
      />
    </div>
  );
}
