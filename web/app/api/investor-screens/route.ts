import { NextRequest, NextResponse } from "next/server";
import {
  getPortfolioSession,
  isSameSiteJsonRequest,
  portfolioErrorResponse,
  portfolioRest,
} from "../../../lib/portfolio-server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const filterKeys = ["q", "role", "kind", "sector", "country", "stage", "dealType", "since", "until", "minUsd", "maxUsd"] as const;
type ScreenFilters = Record<(typeof filterKeys)[number], string> & { leadOnly: boolean };
type Screen = { id: string; name: string; filters: ScreenFilters; created_at: string; updated_at: string };

function errorResponse(message: string, status: number) {
  return NextResponse.json({ error: message }, { status, headers: { "Cache-Control": "no-store" } });
}

function responseForError(error: unknown) {
  const mapped = portfolioErrorResponse(error);
  return errorResponse(mapped.message, mapped.status);
}

function validateFilters(value: unknown): ScreenFilters | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const record = value as Record<string, unknown>;
  const filters = {} as Record<(typeof filterKeys)[number], string>;
  for (const key of filterKeys) {
    const item = record[key] ?? "";
    if (typeof item !== "string" || item.length > 120) return null;
    filters[key] = item;
  }
  if (record.leadOnly !== undefined && typeof record.leadOnly !== "boolean") return null;
  return { ...filters, leadOnly: record.leadOnly === true };
}

export async function GET() {
  try {
    const session = await getPortfolioSession();
    if (!session) return errorResponse("Sign in to sync private investor screens.", 401);
    const rows = await portfolioRest<Screen[]>(
      session.accessToken,
      "investor_screens?select=id,name,filters,created_at,updated_at&order=updated_at.desc",
    );
    return NextResponse.json(rows, { headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    return responseForError(error);
  }
}

export async function POST(request: NextRequest) {
  if (!isSameSiteJsonRequest(request)) return errorResponse("Invalid request.", 403);
  try {
    const session = await getPortfolioSession();
    if (!session) return errorResponse("Sign in to sync private investor screens.", 401);
    const body = await request.json().catch(() => null) as Record<string, unknown> | null;
    const name = typeof body?.name === "string" ? body.name.trim() : "";
    const filters = validateFilters(body?.filters);
    const id = body?.id;
    if (!name || name.length > 60 || !filters || (id !== undefined && (typeof id !== "string" || !uuidPattern.test(id)))) {
      return errorResponse("Give the screen a name and valid filters.", 400);
    }

    const path = id
      ? `investor_screens?id=eq.${encodeURIComponent(id)}&user_id=eq.${encodeURIComponent(session.user.id)}&select=id,name,filters,created_at,updated_at`
      : "investor_screens?select=id,name,filters,created_at,updated_at";
    const rows = await portfolioRest<Screen[]>(session.accessToken, path, {
      method: id ? "PATCH" : "POST",
      headers: { Prefer: "return=representation" },
      body: JSON.stringify({ ...(id ? {} : { user_id: session.user.id }), name, filters }),
    });
    if (!rows.length) return errorResponse("Saved screen not found.", 404);
    return NextResponse.json(rows[0], { headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    return responseForError(error);
  }
}

export async function DELETE(request: NextRequest) {
  if (!isSameSiteJsonRequest(request)) return errorResponse("Invalid request.", 403);
  try {
    const session = await getPortfolioSession();
    if (!session) return errorResponse("Sign in to manage private investor screens.", 401);
    const body = await request.json().catch(() => null) as Record<string, unknown> | null;
    const id = body?.id;
    if (typeof id !== "string" || !uuidPattern.test(id)) return errorResponse("Invalid screen identifier.", 400);
    const rows = await portfolioRest<Screen[]>(
      session.accessToken,
      `investor_screens?id=eq.${encodeURIComponent(id)}&user_id=eq.${encodeURIComponent(session.user.id)}&select=id`,
      { method: "DELETE", headers: { Prefer: "return=representation" } },
    );
    if (!rows.length) return errorResponse("Saved screen not found.", 404);
    return NextResponse.json({ deleted: true }, { headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    return responseForError(error);
  }
}
