"use client";

import type { AnswerEvent, Source } from "@/lib/types-legacy";

/**
 * The final answer plus its provenance.
 *
 * `approved` comes from the critic. When it is false the answer still renders -
 * suppressing it would be worse - but it is badged so the reader knows the
 * verification gate did not pass.
 */
export function AnswerCard({ answer }: { answer: AnswerEvent }) {
  const unverified =
    !answer.approved || answer.answer.includes("did not pass verification");

  return (
    <div className="answer">
      <span className={`verdict ${unverified ? "warn" : "ok"}`}>
        {unverified ? "⚠ unverified" : "✓ verified by critic"}
        {answer.revisions > 0 &&
          ` · ${answer.revisions} revision${answer.revisions === 1 ? "" : "s"}`}
      </span>

      <div className="answer-body">{renderMarkdownish(answer.answer)}</div>

      {answer.resolved_question &&
        answer.resolved_question !== answer.question && (
          <div className="sources">
            <h4>Interpreted as</h4>
            <div className="source">
              <span className="source-kind memory">memory</span>
              <span>{answer.resolved_question}</span>
            </div>
          </div>
        )}

      {answer.sources.length > 0 && (
        <div className="sources">
          <h4>Sources ({answer.sources.length})</h4>
          {answer.sources.map((source, index) => (
            <SourceRow key={index} source={source} />
          ))}
        </div>
      )}
    </div>
  );
}

function SourceRow({ source }: { source: Source }) {
  const isUrl = source.ref.startsWith("http");
  const isCodeish = source.kind === "sql" || source.kind === "code";

  return (
    <div className="source">
      <span className={`source-kind ${source.kind}`}>{source.kind}</span>
      <span>
        {source.title}
        {source.ref && !isCodeish && (
          <>
            {" — "}
            {isUrl ? (
              <a href={source.ref} target="_blank" rel="noopener noreferrer">
                {source.ref}
              </a>
            ) : (
              <span className="source-ref">{source.ref}</span>
            )}
          </>
        )}
      </span>
    </div>
  );
}

/**
 * Minimal markdown rendering: paragraphs, `- ` bullets, and **bold**.
 *
 * Deliberately not a markdown library. The answer is model-generated text, and
 * a full renderer with raw-HTML support would be an XSS vector for anything
 * that reached the model through a retrieved document. Everything here goes
 * through React's text escaping.
 */
function renderMarkdownish(text: string) {
  const blocks = text.split(/\n{2,}/);

  return blocks.map((block, blockIndex) => {
    const lines = block.split("\n");
    const isList = lines.every((line) => /^\s*[-*]\s+/.test(line));

    if (isList) {
      return (
        <ul key={blockIndex}>
          {lines.map((line, i) => (
            <li key={i}>{bold(line.replace(/^\s*[-*]\s+/, ""))}</li>
          ))}
        </ul>
      );
    }

    return <p key={blockIndex}>{bold(block)}</p>;
  });
}

function bold(text: string) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? (
      <strong key={i}>{part.slice(2, -2)}</strong>
    ) : (
      <span key={i}>{part}</span>
    ),
  );
}
