export type ChatResponse = {
  conversation_id: string;
  reply: string;
};

function apiUrl(path: string): string {
  const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  return `${base}${path}`;
}

async function parseErrorDetail(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
  } catch {
    // fall through to generic message
  }
  return "Something went wrong. Please try again.";
}

export async function sendTestChatMessage(
  token: string,
  agentId: string,
  visitorId: string,
  message: string
): Promise<ChatResponse> {
  const res = await fetch(apiUrl("/api/chat"), {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ agent_id: agentId, visitor_id: visitorId, message }),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}
