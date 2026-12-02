import { AssistantAnswer } from "./AssistantAnswer";
import type { AssistantExchange } from "./useAssistantSession";

export function AssistantHistory({ history, applyLink = false }: { history: AssistantExchange[]; applyLink?: boolean }) {
  if (history.length === 0) return null;
  return (
    <ol className="assistant-history" aria-label="Questions this session">
      {history.map((x) => (
        <li key={x.id} className="card">
          <p className="assistant-question">
            <strong>{x.question}</strong>
            {x.scopeLabel ? <small className="muted"> · {x.scopeLabel}</small> : null}
          </p>
          <AssistantAnswer answer={x.answer} applyLink={applyLink} />
        </li>
      ))}
    </ol>
  );
}
