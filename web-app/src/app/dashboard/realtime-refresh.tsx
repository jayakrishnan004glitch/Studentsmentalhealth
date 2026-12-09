"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { createClient } from "@/utils/supabase/client";

/**
 * Subscribes to changes on public.alerts (Supabase Realtime, filtered by the
 * "alerts: staff read" RLS policy) and re-renders the page when one arrives.
 * The payload is ignored: fresh data always comes from the backend.
 */
export function RealtimeRefresh() {
  const router = useRouter();
  const [live, setLive] = useState(false);

  useEffect(() => {
    const supabase = createClient();
    let timer: ReturnType<typeof setTimeout> | undefined;
    // Debounce bursts (e.g. several events in one transaction).
    const refresh = () => {
      clearTimeout(timer);
      timer = setTimeout(() => router.refresh(), 300);
    };
    const channel = supabase
      .channel("alerts-feed")
      .on("postgres_changes", { event: "*", schema: "public", table: "alerts" }, () => refresh())
      .on("postgres_changes", { event: "*", schema: "public", table: "signup_requests" }, () =>
        refresh(),
      )
      .subscribe((status) => setLive(status === "SUBSCRIBED"));
    return () => {
      clearTimeout(timer);
      supabase.removeChannel(channel);
    };
  }, [router]);

  return (
    <span
      className="inline-flex items-center gap-1.5 text-xs text-zinc-500"
      title={live ? "New alerts appear automatically" : "Connecting to live updates…"}
    >
      <span
        className={`size-2 rounded-full ${live ? "bg-emerald-500" : "bg-zinc-400"}`}
        aria-hidden
      />
      {live ? "Live" : "Connecting…"}
    </span>
  );
}
