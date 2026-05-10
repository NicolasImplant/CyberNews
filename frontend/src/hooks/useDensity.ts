"use client";

import { useState, useEffect } from "react";
import { config } from "@/lib/config";

interface DensityState {
  activePortCount: number;
  speedMultiplier: number;
}

function computeInitialPortCount(): number {
  if (config.density.mode === "static") return config.ports.count;
  return Math.max(1, Math.round(config.density.start * config.ports.count));
}

export function useDensity(): DensityState {
  const [state, setState] = useState<DensityState>({
    activePortCount: computeInitialPortCount(),
    speedMultiplier: 1.0,
  });

  useEffect(() => {
    const isStatic = config.density.mode === "static";
    const noAcceleration = !config.speed.acceleration;

    // Nada que calcular en modo estático sin aceleración
    if (isStatic && noAcceleration) return;

    const startedAt = Date.now();
    const durationMs = config.density.durationMin * 60 * 1000;

    const id = setInterval(() => {
      const elapsedMs = Date.now() - startedAt;
      const elapsedMin = elapsedMs / 60_000;
      const progress = Math.min(elapsedMs / durationMs, 1);

      let activePortCount = config.ports.count;
      if (!isStatic) {
        const startPorts = Math.max(1, Math.round(config.density.start * config.ports.count));
        const targetPorts = Math.round(config.density.target * config.ports.count);
        activePortCount = Math.round(startPorts + progress * (targetPorts - startPorts));
      }

      // La aceleración no tiene techo: crea tensión narrativa progresiva
      const speedMultiplier = config.speed.acceleration
        ? 1 + config.speed.accelerationRate * elapsedMin
        : 1.0;

      setState({ activePortCount, speedMultiplier });
    }, 5_000); // granularidad de 5s — suficiente para cambios a escala de minutos

    return () => clearInterval(id);
  }, []);

  return state;
}
