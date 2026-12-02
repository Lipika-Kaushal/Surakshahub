import { useCallback, useState } from "react";
import { assistantApi } from "../api/endpoints";
import type { AskIn, AskOut } from "../api/types";
import { friendlyAssistantError } from "../utils/assistant";

export interface AssistantExchange {
  id: number;
  question: string;
  scopeLabel: string;
  answer: AskOut;
}

/** In-memory Q&A history for one page visit (no storage). Newest first. */
export function useAssistantSession() {
  const [history, setHistory] = useState<AssistantExchange[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const ask = useCallback(async (body: AskIn, scopeLabel: string): Promise<boolean> => {
    setBusy(true);
    setError(null);
    try {
      const answer = await assistantApi.ask(body);
      setHistory((h) => [{ id: Date.now() + h.length, question: body.question, scopeLabel, answer }, ...h]);
      return true;
    } catch (err) {
      setError(friendlyAssistantError(err));
      return false;
    } finally {
      setBusy(false);
    }
  }, []);

  const clear = useCallback(() => setHistory([]), []);
  return { history, busy, error, ask, clear };
}
