import { NextRequest, NextResponse } from "next/server";

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ slug: string[] }> },
) {
  const { slug } = await params;
  const path = slug.join("/");

  return NextResponse.json({
    status: "ok",
    message: `Cron endpoint /${path} acknowledged`,
    path,
    timestamp: new Date().toISOString(),
  });
}

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ slug: string[] }> },
) {
  const { slug } = await params;
  const path = slug.join("/");
  const body = await request.json().catch(() => ({}));

  return NextResponse.json({
    status: "ok",
    message: `Cron webhook /${path} received`,
    path,
    body,
    timestamp: new Date().toISOString(),
  });
}
