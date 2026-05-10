export interface Port {
  id: number;
  y: number;
  free: boolean;
}

export function computePortPositions(
  count: number,
  height: number,
  marginTop: number,
  marginBottom: number,
  distribution: "even" | "random",
  fontSizePx: number
): number[] {
  const usable = height - marginTop - marginBottom;
  const step = usable / count;

  // Posiciones base: centradas verticalmente en su slot
  const base = Array.from(
    { length: count },
    (_, i) => Math.round(marginTop + i * step + (step - fontSizePx) / 2)
  );

  if (distribution === "even") return base;

  // "random": mezcla los slots para romper el patrón visual sin solapamiento
  for (let i = base.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [base[i], base[j]] = [base[j], base[i]];
  }
  return base;
}

export function buildPorts(
  count: number,
  height: number,
  marginTop: number,
  marginBottom: number,
  distribution: "even" | "random",
  fontSizePx: number
): Port[] {
  const positions = computePortPositions(count, height, marginTop, marginBottom, distribution, fontSizePx);
  return positions.map((y, id) => ({ id, y, free: true }));
}
