import { NextRequest, NextResponse } from "next/server";
import { MOCK_EVENTS } from "@/lib/mock-events";
import { Trap } from "@/lib/api";

export async function GET(req: NextRequest): Promise<NextResponse<Trap[]>> {
  const { searchParams } = req.nextUrl;

  const limit = Math.min(parseInt(searchParams.get("limit") ?? "20", 10), 100);
  const offset = parseInt(searchParams.get("offset") ?? "0", 10);
  const category = searchParams.get("category");
  const fromYear = searchParams.get("from_year") ? parseInt(searchParams.get("from_year")!, 10) : null;
  const toYear = searchParams.get("to_year") ? parseInt(searchParams.get("to_year")!, 10) : null;

  let events = [...MOCK_EVENTS];

  if (category) events = events.filter((e) => e.category === category);
  if (fromYear !== null) events = events.filter((e) => e.year >= fromYear);
  if (toYear !== null) events = events.filter((e) => e.year <= toYear);

  events.sort((a, b) => b.year - a.year);

  const page = events.slice(offset, offset + limit);

  return NextResponse.json(page);
}
