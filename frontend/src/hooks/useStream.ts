"use client";

import { useEffect, useRef, useCallback, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Trap, fetchEvents } from "@/lib/api";
import { config } from "@/lib/config";

interface UseStreamResult {
  dequeue: () => Trap | undefined;
  queueSize: number;
  isLoading: boolean;
}

export function useStream(): UseStreamResult {
  const queryClient = useQueryClient();

  const queueRef = useRef<Trap[]>([]);
  const offsetRef = useRef(0);
  const fetchingRef = useRef(false);

  const [queueSize, setQueueSize] = useState(0);
  const [isLoading, setIsLoading] = useState(true);

  const fetchBatch = useCallback(async () => {
    if (fetchingRef.current) return;
    fetchingRef.current = true;
    setIsLoading(true);

    try {
      const events = await queryClient.fetchQuery<Trap[]>({
        queryKey: ["events", offsetRef.current],
        queryFn: () =>
          fetchEvents(config.queue.apiBaseUrl, {
            limit: config.queue.batchSize,
            offset: offsetRef.current,
          }),
        // Mismo offset no se re-fetcha dentro del intervalo de polling
        staleTime: config.queue.pollIntervalMs,
      });

      // Añadir a cola y reordenar por prioridad (1 = más urgente)
      queueRef.current.push(...events);
      queueRef.current.sort((a, b) => a.priority - b.priority);

      // Avanzar offset; si llegamos al final de los datos, volvemos al inicio
      offsetRef.current += events.length;
      if (events.length < config.queue.batchSize) {
        offsetRef.current = 0;
      }

      setQueueSize(queueRef.current.length);
    } catch (err) {
      console.error("[useStream] fetch error:", err);
    } finally {
      fetchingRef.current = false;
      setIsLoading(false);
    }
  }, [queryClient]);

  // Fetch inicial al montar
  useEffect(() => {
    fetchBatch();
  }, [fetchBatch]);

  // Polling: re-fetcha cuando el buffer cae por debajo del umbral
  useEffect(() => {
    const id = setInterval(() => {
      if (queueRef.current.length < config.queue.minBuffer) {
        fetchBatch();
      }
    }, config.queue.pollIntervalMs);
    return () => clearInterval(id);
  }, [fetchBatch]);

  const dequeue = useCallback((): Trap | undefined => {
    const trap = queueRef.current.shift();
    if (trap !== undefined) {
      setQueueSize(queueRef.current.length);
    }
    return trap;
  }, []);

  return { dequeue, queueSize, isLoading };
}
