"use client";

import { useEffect, useRef, useCallback } from "react";
import { Port, buildPorts } from "@/lib/ports";
import { config } from "@/lib/config";

interface PortManager {
  claimPort: () => number | null;
  releasePort: (id: number) => void;
  getPortY: (id: number) => number;
}

export function usePortManager(height: number, activePortCount: number): PortManager {
  const portsRef = useRef<Port[]>([]);
  // Ref para activePortCount: permite que claimPort sea estable sin incluirlo en deps
  const activePortsRef = useRef(activePortCount);

  useEffect(() => {
    activePortsRef.current = activePortCount;
  }, [activePortCount]);

  // Recalcular posiciones cuando cambia la altura (ej. resize)
  useEffect(() => {
    if (height === 0) return;
    portsRef.current = buildPorts(
      config.ports.count,
      height,
      config.ports.marginTopPx,
      config.ports.marginBottomPx,
      config.ports.distribution,
      config.screen.fontSizePx
    );
  }, [height]);

  const claimPort = useCallback((): number | null => {
    // Solo considera puertos dentro del límite de densidad activo
    const free = portsRef.current.filter(
      (p) => p.free && p.id < activePortsRef.current
    );
    if (free.length === 0) return null;
    const port = free[Math.floor(Math.random() * free.length)];
    port.free = false;
    return port.id;
  }, []);

  const releasePort = useCallback((id: number): void => {
    const port = portsRef.current.find((p) => p.id === id);
    if (port) port.free = true;
  }, []);

  const getPortY = useCallback((id: number): number => {
    return portsRef.current.find((p) => p.id === id)?.y ?? 0;
  }, []);

  return { claimPort, releasePort, getPortY };
}
