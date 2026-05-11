"use client";

import { useEffect, useRef } from "react";
import { Trap } from "@/lib/api";
import { config } from "@/lib/config";

const FADE_IN_PX = 80;

const GLOW_YEAR = "0 0 2px #fff, 0 0 8px #fff, 0 0 20px rgba(255,255,255,0.85), 0 0 45px rgba(255,255,255,0.45)";
const GLOW_TEXT = "0 0 2px #fff, 0 0 8px #fff, 0 0 18px rgba(255,255,255,0.75), 0 0 40px rgba(255,255,255,0.35)";

interface Props {
  trap: Trap;
  portY: number;
  screenWidth: number;
  onComplete: () => void;
}

export function TrapRenderer({ trap, portY, screenWidth, onComplete }: Props) {
  const elRef = useRef<HTMLDivElement>(null);
  const rafRef = useRef<number>(0);
  const onCompleteRef = useRef(onComplete);
  onCompleteRef.current = onComplete;

  useEffect(() => {
    const el = elRef.current;
    if (!el) return;

    let cancelled = false;

    async function start() {
      // Medir DESPUÉS de que las fuentes estén listas.
      // Si JetBrains Mono ya cargó (caso habitual), se resuelve en el mismo frame.
      await document.fonts.ready;
      if (cancelled) return;

      const textWidth = el!.offsetWidth;
      const startX = screenWidth + config.display.trapEntryOffsetPx;
      const speed = config.speed.basePxPerSec * trap.speed_modifier;
      let x = startX;
      let last: number | null = null;

      function tick(ts: number) {
        if (last === null) last = ts;
        const dt = Math.min((ts - last) / 1000, 0.05);
        last = ts;

        x -= speed * dt;
        el!.style.transform = `translateX(${x}px)`;

        // Fade-in: de 0 a 1 en los primeros FADE_IN_PX tras cruzar el viewport
        const entered = screenWidth - x;
        el!.style.opacity =
          entered <= 0 ? "0" : String(Math.min(1, entered / FADE_IN_PX));

        if (x < -textWidth) {
          onCompleteRef.current();
          return;
        }

        rafRef.current = requestAnimationFrame(tick);
      }

      rafRef.current = requestAnimationFrame(tick);
    }

    start();

    return () => {
      cancelled = true;
      cancelAnimationFrame(rafRef.current);
    };
  }, [trap, screenWidth]);

  const { labelSeparator, labelSpacingPx } = config.display;
  const { fontFamily, fontSizePx } = config.screen;

  return (
    <div
      ref={elRef}
      style={{
        position: "absolute",
        top: portY,
        left: 0,
        transform: `translateX(${screenWidth + config.display.trapEntryOffsetPx}px)`,
        opacity: 0,
        whiteSpace: "nowrap",
        fontFamily,
        fontSize: fontSizePx,
        lineHeight: 1,
        letterSpacing: "0.02em",
        userSelect: "none",
        pointerEvents: "none",
        willChange: "transform, opacity",
      }}
    >
      <span
        style={{
          color: "#ffffff",
          fontWeight: trap.weight === "bold" ? 700 : 400,
          textShadow: GLOW_YEAR,
        }}
      >
        {trap.year}
      </span>
      <span
        style={{
          color: "rgba(255,255,255,0.55)",
          marginRight: labelSpacingPx,
        }}
      >
        {labelSeparator}
      </span>
      <span
        style={{
          color: "#ffffff",
          letterSpacing: "0.03em",
          textShadow: GLOW_TEXT,
        }}
      >
        {trap.content}
      </span>
    </div>
  );
}
