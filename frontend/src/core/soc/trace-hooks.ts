"use client";

import {
  hashKey,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useMemo, useRef } from "react";

import { useAuth } from "@/core/auth/AuthProvider";

import {
  SocApiError,
  createSocIdempotencyKey,
  getSocTraceRun,
  operateSocTraceInvestigation,
  requestSocTraceInvestigation,
} from "./api";
import {
  preferNewerTraceView,
  socTracePollingInterval,
  type SocTraceRunView,
} from "./trace";
import type { SocRequestContext } from "./types";

export const socTraceRunKey = (runId: string, actorId?: string) =>
  ["soc-trace", actorId, runId] as const;

type TraceCommand =
  | { action: "manual" }
  | {
      action: "cancel" | "resume";
      investigationId: string;
      expectedVersion: number;
    };

export function useSocTraceInvestigation(runId: string) {
  const { user } = useAuth();
  const context: SocRequestContext = useMemo(
    () => ({
      actorId: user?.id ?? user?.email ?? "soc-web",
      surface: "web",
    }),
    [user?.id, user?.email],
  );
  const client = useQueryClient();
  const queryKey = socTraceRunKey(runId, context.actorId);
  const pending = useRef(new Map<string, string>());
  const query = useQuery({
    queryKey,
    queryFn: async ({ signal }) => {
      const incoming = await getSocTraceRun(runId, context, signal);
      return preferNewerTraceView(
        client.getQueryData<SocTraceRunView | null>(queryKey),
        incoming,
      );
    },
    retry: false,
    staleTime: 0,
    refetchInterval: (query) =>
      socTracePollingInterval(query.state.data?.investigation?.status),
    refetchIntervalInBackground: false,
  });
  const mutation = useMutation({
    retry: false,
    mutationFn: async (command: TraceCommand) => {
      const identity = hashKey([context.actorId, runId, command]);
      const key = pending.current.get(identity) ?? createSocIdempotencyKey();
      pending.current.set(identity, key);
      const operationContext = { ...context, idempotencyKey: key };
      try {
        const view =
          command.action === "manual"
            ? await requestSocTraceInvestigation(runId, operationContext)
            : await operateSocTraceInvestigation(
                command.investigationId,
                command.action,
                command.expectedVersion,
                operationContext,
              );
        pending.current.delete(identity);
        return { view, queryKey };
      } catch (error) {
        // Lost responses preserve the same operation ID for an explicit retry.
        if (
          error instanceof SocApiError &&
          error.status >= 400 &&
          error.status < 500
        )
          pending.current.delete(identity);
        throw error;
      }
    },
    onSuccess: async ({ view, queryKey: savedKey }) => {
      await client.cancelQueries({ queryKey: savedKey });
      client.setQueryData<SocTraceRunView | null>(savedKey, (old) =>
        preferNewerTraceView(old, view),
      );
      void client.invalidateQueries({ queryKey: savedKey });
    },
    onError: (error) => {
      if (error instanceof SocApiError && error.status === 409)
        void client.invalidateQueries({ queryKey });
    },
  });
  return { query, mutation };
}
