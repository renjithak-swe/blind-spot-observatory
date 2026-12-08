import { useEffect } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchSession, type SessionInfo } from "./auth";

/** The current browser session; refreshed whenever sign-in state changes ("bso-auth"). */
export function useSession(): SessionInfo | undefined {
  const qc = useQueryClient();
  useEffect(() => {
    // Only the session itself: a 401 fires this too, and refetching everything would loop.
    const refresh = () => { void qc.invalidateQueries({ queryKey: ["auth-session"] }); };
    window.addEventListener("bso-auth", refresh);
    return () => window.removeEventListener("bso-auth", refresh);
  }, [qc]);
  return useQuery({ queryKey: ["auth-session"], queryFn: fetchSession, staleTime: 60_000 }).data;
}
