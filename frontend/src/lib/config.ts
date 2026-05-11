import { z } from "zod";

const booleanFromString = z
  .union([z.literal("true"), z.literal("false"), z.boolean()])
  .transform((v) => v === true || v === "true");

const envSchema = z.object({
  // Pantalla
  NEXT_PUBLIC_BG_COLOR: z.string().regex(/^#[0-9a-fA-F]{6}$/),
  NEXT_PUBLIC_FONT_FAMILY: z.string().min(1),
  NEXT_PUBLIC_FONT_SIZE_PX: z.coerce.number().int().positive(),

  // Puertos
  NEXT_PUBLIC_PORT_COUNT: z.coerce.number().int().min(1).max(32),
  NEXT_PUBLIC_PORT_MARGIN_TOP_PX: z.coerce.number().int().nonnegative(),
  NEXT_PUBLIC_PORT_MARGIN_BOTTOM_PX: z.coerce.number().int().nonnegative(),
  NEXT_PUBLIC_PORT_DISTRIBUTION: z.enum(["even", "random"]),

  // Velocidad
  NEXT_PUBLIC_BASE_SPEED_PX_PER_SEC: z.coerce.number().positive(),
  NEXT_PUBLIC_SPEED_ACCELERATION: booleanFromString,
  NEXT_PUBLIC_ACCELERATION_RATE: z.coerce.number().nonnegative(),

  // Cola y API
  NEXT_PUBLIC_API_BASE_URL: z.string().url(),
  NEXT_PUBLIC_API_POLL_INTERVAL_MS: z.coerce.number().int().positive(),
  NEXT_PUBLIC_BATCH_SIZE: z.coerce.number().int().positive(),
  NEXT_PUBLIC_QUEUE_MIN_BUFFER: z.coerce.number().int().nonnegative(),
  NEXT_PUBLIC_DISPATCH_INTERVAL_MS: z.coerce.number().int().nonnegative(),

  // Separador y espaciado
  NEXT_PUBLIC_LABEL_SEPARATOR: z.string().min(1),
  NEXT_PUBLIC_LABEL_SPACING_PX: z.coerce.number().int().nonnegative(),

  // Gaps
  NEXT_PUBLIC_TRAP_ENTRY_OFFSET_PX: z.coerce.number().int().nonnegative(),

  // Densidad progresiva
  NEXT_PUBLIC_DENSITY_MODE: z.enum(["static", "progressive"]),
  NEXT_PUBLIC_DENSITY_START: z.coerce.number().min(0).max(1),
  NEXT_PUBLIC_DENSITY_TARGET: z.coerce.number().min(0).max(1),
  NEXT_PUBLIC_DENSITY_DURATION_MIN: z.coerce.number().positive(),
});

function parseConfig() {
  const result = envSchema.safeParse({
    NEXT_PUBLIC_BG_COLOR: process.env.NEXT_PUBLIC_BG_COLOR,
    NEXT_PUBLIC_FONT_FAMILY: process.env.NEXT_PUBLIC_FONT_FAMILY,
    NEXT_PUBLIC_FONT_SIZE_PX: process.env.NEXT_PUBLIC_FONT_SIZE_PX,
    NEXT_PUBLIC_PORT_COUNT: process.env.NEXT_PUBLIC_PORT_COUNT,
    NEXT_PUBLIC_PORT_MARGIN_TOP_PX: process.env.NEXT_PUBLIC_PORT_MARGIN_TOP_PX,
    NEXT_PUBLIC_PORT_MARGIN_BOTTOM_PX: process.env.NEXT_PUBLIC_PORT_MARGIN_BOTTOM_PX,
    NEXT_PUBLIC_PORT_DISTRIBUTION: process.env.NEXT_PUBLIC_PORT_DISTRIBUTION,
    NEXT_PUBLIC_BASE_SPEED_PX_PER_SEC: process.env.NEXT_PUBLIC_BASE_SPEED_PX_PER_SEC,
    NEXT_PUBLIC_SPEED_ACCELERATION: process.env.NEXT_PUBLIC_SPEED_ACCELERATION,
    NEXT_PUBLIC_ACCELERATION_RATE: process.env.NEXT_PUBLIC_ACCELERATION_RATE,
    NEXT_PUBLIC_API_BASE_URL: process.env.NEXT_PUBLIC_API_BASE_URL,
    NEXT_PUBLIC_API_POLL_INTERVAL_MS: process.env.NEXT_PUBLIC_API_POLL_INTERVAL_MS,
    NEXT_PUBLIC_BATCH_SIZE: process.env.NEXT_PUBLIC_BATCH_SIZE,
    NEXT_PUBLIC_QUEUE_MIN_BUFFER: process.env.NEXT_PUBLIC_QUEUE_MIN_BUFFER,
    NEXT_PUBLIC_DISPATCH_INTERVAL_MS: process.env.NEXT_PUBLIC_DISPATCH_INTERVAL_MS,
    NEXT_PUBLIC_LABEL_SEPARATOR: process.env.NEXT_PUBLIC_LABEL_SEPARATOR,
    NEXT_PUBLIC_LABEL_SPACING_PX: process.env.NEXT_PUBLIC_LABEL_SPACING_PX,
    NEXT_PUBLIC_TRAP_ENTRY_OFFSET_PX: process.env.NEXT_PUBLIC_TRAP_ENTRY_OFFSET_PX,
    NEXT_PUBLIC_DENSITY_MODE: process.env.NEXT_PUBLIC_DENSITY_MODE,
    NEXT_PUBLIC_DENSITY_START: process.env.NEXT_PUBLIC_DENSITY_START,
    NEXT_PUBLIC_DENSITY_TARGET: process.env.NEXT_PUBLIC_DENSITY_TARGET,
    NEXT_PUBLIC_DENSITY_DURATION_MIN: process.env.NEXT_PUBLIC_DENSITY_DURATION_MIN,
  });
  if (!result.success) {
    const issues = result.error.issues
      .map((i) => `  ${i.path.join(".")}: ${i.message}`)
      .join("\n");
    throw new Error(`[ConfigProvider] Variables de entorno inválidas:\n${issues}`);
  }
  const e = result.data;
  return {
    screen: {
      bgColor: e.NEXT_PUBLIC_BG_COLOR,
      fontFamily: e.NEXT_PUBLIC_FONT_FAMILY,
      fontSizePx: e.NEXT_PUBLIC_FONT_SIZE_PX,
    },
    ports: {
      count: e.NEXT_PUBLIC_PORT_COUNT,
      marginTopPx: e.NEXT_PUBLIC_PORT_MARGIN_TOP_PX,
      marginBottomPx: e.NEXT_PUBLIC_PORT_MARGIN_BOTTOM_PX,
      distribution: e.NEXT_PUBLIC_PORT_DISTRIBUTION,
    },
    speed: {
      basePxPerSec: e.NEXT_PUBLIC_BASE_SPEED_PX_PER_SEC,
      acceleration: e.NEXT_PUBLIC_SPEED_ACCELERATION,
      accelerationRate: e.NEXT_PUBLIC_ACCELERATION_RATE,
    },
    queue: {
      apiBaseUrl: e.NEXT_PUBLIC_API_BASE_URL,
      pollIntervalMs: e.NEXT_PUBLIC_API_POLL_INTERVAL_MS,
      batchSize: e.NEXT_PUBLIC_BATCH_SIZE,
      minBuffer: e.NEXT_PUBLIC_QUEUE_MIN_BUFFER,
      dispatchIntervalMs: e.NEXT_PUBLIC_DISPATCH_INTERVAL_MS,
    },
    display: {
      labelSeparator: e.NEXT_PUBLIC_LABEL_SEPARATOR,
      labelSpacingPx: e.NEXT_PUBLIC_LABEL_SPACING_PX,
      trapEntryOffsetPx: e.NEXT_PUBLIC_TRAP_ENTRY_OFFSET_PX,
    },
    density: {
      mode: e.NEXT_PUBLIC_DENSITY_MODE,
      start: e.NEXT_PUBLIC_DENSITY_START,
      target: e.NEXT_PUBLIC_DENSITY_TARGET,
      durationMin: e.NEXT_PUBLIC_DENSITY_DURATION_MIN,
    },
  } as const;
}

export type AppConfig = ReturnType<typeof parseConfig>;

// Singleton — se evalúa una vez al iniciar el módulo
export const config = parseConfig();
