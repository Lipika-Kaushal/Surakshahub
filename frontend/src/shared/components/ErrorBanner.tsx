import { ApiError } from "../api/client";

export function ErrorBanner({ error }: { error: unknown }) {
  if (!error) return null;
  const message = error instanceof Error ? error.message : "Something went wrong";
  const ref = error instanceof ApiError ? error.correlationId : null;
  return (
    <div role="alert" className="alert">
      {message}
      {ref ? <small> (ref: {ref})</small> : null}
    </div>
  );
}
