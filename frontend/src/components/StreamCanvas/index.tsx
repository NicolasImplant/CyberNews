"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { TrapRenderer } from "@/components/TrapRenderer";
import { useScreenSize } from "@/hooks/useScreenSize";
import { usePortManager } from "@/hooks/usePortManager";
import { useStream } from "@/hooks/useStream";
import { useDensity } from "@/hooks/useDensity";
import { config } from "@/lib/config";
import { Trap } from "@/lib/api";

interface ActiveTrap {
  trap: Trap;
  portId: number;
  instanceKey: number;
}

// Scanlines: líneas horizontales muy sutiles, patrón de 4px
const SCANLINES: React.CSSProperties = {
  position: "absolute",
  inset: 0,
  backgroundImage:
    "repeating-linear-gradient(to bottom, transparent 0, transparent 3px, rgba(0,0,0,0.07) 3px, rgba(0,0,0,0.07) 4px)",
  pointerEvents: "none",
  zIndex: 10,
};

// Vignette: oscurece los bordes para dar profundidad
const VIGNETTE: React.CSSProperties = {
  position: "absolute",
  inset: 0,
  background:
    "radial-gradient(ellipse at 50% 50%, transparent 48%, rgba(0,0,0,0.72) 100%)",
  pointerEvents: "none",
  zIndex: 11,
};

// Cursor de inicialización — solo visible hasta el primer trap en pantalla
const INIT_CURSOR: React.CSSProperties = {
  position: "absolute",
  bottom: 24,
  right: 28,
  fontFamily: "var(--font-mono), monospace",
  fontSize: 11,
  color: "#1c1c1c",
  letterSpacing: "0.18em",
  textTransform: "uppercase",
  animation: "blink 1.1s step-end infinite",
  zIndex: 20,
};

export function StreamCanvas() {
  const { width, height } = useScreenSize();
  const { activePortCount, speedMultiplier } = useDensity();
  const { claimPort, releasePort, getPortY } = usePortManager(height, activePortCount);
  const { dequeue, isLoading } = useStream();
  const [activeTraps, setActiveTraps] = useState<ActiveTrap[]>([]);

  const instanceCounter = useRef(0);
  const speedMultiplierRef = useRef(speedMultiplier);
  useEffect(() => { speedMultiplierRef.current = speedMultiplier; }, [speedMultiplier]);

  useEffect(() => {
    if (!width || !height) return;

    const id = setInterval(() => {
      const trap = dequeue();
      if (!trap) return;

      const portId = claimPort();
      if (portId === null) return;

      const dispatchedTrap: Trap =
        speedMultiplierRef.current === 1.0
          ? trap
          : { ...trap, speed_modifier: trap.speed_modifier * speedMultiplierRef.current };

      instanceCounter.current++;
      const instanceKey = instanceCounter.current;
      setActiveTraps((prev) => [...prev, { trap: dispatchedTrap, portId, instanceKey }]);
    }, config.queue.dispatchIntervalMs);

    return () => clearInterval(id);
  }, [width, height, claimPort, dequeue]);

  const handleComplete = useCallback(
    (portId: number, instanceKey: number) => {
      releasePort(portId);
      setActiveTraps((prev) => prev.filter((t) => t.instanceKey !== instanceKey));
    },
    [releasePort]
  );

  if (!width || !height) return null;

  return (
    <div
      style={{
        position: "relative",
        width,
        height,
        background: config.screen.bgColor,
        overflow: "hidden",
      }}
    >
      {activeTraps.map(({ trap, portId, instanceKey }) => (
        <TrapRenderer
          key={instanceKey}
          trap={trap}
          portY={getPortY(portId)}
          screenWidth={width}
          onComplete={() => handleComplete(portId, instanceKey)}
        />
      ))}

      {/* Capas atmosféricas — encima de los traps, no bloquean eventos */}
      <div aria-hidden style={SCANLINES} />
      <div aria-hidden style={VIGNETTE} />

      {/* Cursor de inicialización: solo durante la carga inicial */}
      {isLoading && activeTraps.length === 0 && (
        <span aria-hidden style={INIT_CURSOR}>init_</span>
      )}
    </div>
  );
}
