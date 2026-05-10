import { z } from "zod";

export const trapSchema = z.object({
  id: z.string().min(1),
  label: z.string().min(1),
  content: z.string().min(1),
  year: z.number().int(),
  category: z.string().min(1),
  accent_color: z.string().regex(/^#[0-9a-fA-F]{6}$/),
  weight: z.enum(["normal", "bold"]),
  speed_modifier: z.number().positive(),
  priority: z.number().int().min(1),
});

export type Trap = z.infer<typeof trapSchema>;

const eventsResponseSchema = z.array(trapSchema);

export interface FetchEventsParams {
  limit: number;
  offset?: number;
  category?: string;
  from_year?: number;
  to_year?: number;
}

export async function fetchEvents(
  baseUrl: string,
  params: FetchEventsParams
): Promise<Trap[]> {
  const query = new URLSearchParams({
    limit: String(params.limit),
    ...(params.offset !== undefined && { offset: String(params.offset) }),
    ...(params.category && { category: params.category }),
    ...(params.from_year !== undefined && { from_year: String(params.from_year) }),
    ...(params.to_year !== undefined && { to_year: String(params.to_year) }),
  });

  const res = await fetch(`${baseUrl}/events?${query}`);
  if (!res.ok) throw new Error(`API error ${res.status}: ${res.statusText}`);

  const data = await res.json();
  return eventsResponseSchema.parse(data);
}
