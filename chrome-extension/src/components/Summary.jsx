import React, { useState } from "react";

export default function Summary({
  summaryData,
  onGenerateSummary,
  isLoading,
  hasIndexedSources,
}) {
  const [detailLevel, setDetailLevel] = useState("detailed");

  return (
    <div className="panel-scroll">
      <div className="controls-row">
        <div className="segmented">
          <button
            type="button"
            className={detailLevel === "short" ? "seg-active" : ""}
            onClick={() => setDetailLevel("short")}
          >
            Short
          </button>
          <button
            type="button"
            className={detailLevel === "detailed" ? "seg-active" : ""}
            onClick={() => setDetailLevel("detailed")}
          >
            Detailed
          </button>
        </div>

        <button
          type="button"
          className="primary-btn"
          disabled={!hasIndexedSources || isLoading}
          onClick={() => onGenerateSummary(detailLevel)}
        >
          {isLoading ? "Summarizing..." : "Generate Summary"}
        </button>
      </div>

      {!summaryData ? (
        <div className="empty-state">
          <h4>AI-Powered Summarization</h4>
          <p>
            Generate a concise or detailed overview, extract key takeaways, and identify
            core concepts from the indexed webpage(s).
          </p>
        </div>
      ) : (
        <div className="summary-result">
          <section className="card">
            <h4>Summary</h4>
            <p className="summary-text">{summaryData.summary}</p>
          </section>

          {summaryData.key_points?.length > 0 && (
            <section className="card">
              <h4>Key Points</h4>
              <ul className="bullet-list">
                {summaryData.key_points.map((point, idx) => (
                  <li key={idx}>{point}</li>
                ))}
              </ul>
            </section>
          )}

          {summaryData.key_concepts?.length > 0 && (
            <section className="card">
              <h4>Key Concepts</h4>
              <div className="tag-list">
                {summaryData.key_concepts.map((concept, idx) => (
                  <span key={idx} className="concept-tag">
                    {concept}
                  </span>
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
