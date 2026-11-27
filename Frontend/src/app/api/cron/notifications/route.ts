import { NextRequest, NextResponse } from "next/server";

export async function GET(request: NextRequest) {
  const task = request.nextUrl.searchParams.get("task");
  
  if (task === "dsa" || task === "dsar") {
    return NextResponse.json({ 
      status: "ok", 
      message: "DSAR notification cron acknowledged",
      task: "dsar",
      timestamp: new Date().toISOString()
    });
  }

  return NextResponse.json({ 
    status: "ok", 
    message: "Cron endpoint acknowledged",
    task: task || "unknown",
    timestamp: new Date().toISOString()
  });
}

export async function POST(request: NextRequest) {
  const body = await request.json().catch(() => ({}));
  const task = body.task || request.nextUrl.searchParams.get("task");
  
  return NextResponse.json({ 
    status: "ok", 
    message: "Cron webhook received",
    task: task || "unknown",
    timestamp: new Date().toISOString()
  });
}