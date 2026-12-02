export function ErrorMessage({ error }: { error: unknown }) {
  const msg = error instanceof Error ? error.message : "An unexpected error occurred";
  return <div className="error-box" role="alert">{msg}</div>;
}
