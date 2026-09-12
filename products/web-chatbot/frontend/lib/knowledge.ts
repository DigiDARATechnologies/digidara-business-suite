export type KnowledgeSource = {
  source_name: string;
  chunk_count: number;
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

export async function listKnowledgeSources(token: string, agentId: string): Promise<KnowledgeSource[]> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/knowledge`), {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}

export async function uploadKnowledgeText(
  token: string,
  agentId: string,
  text: string,
  sourceName: string
): Promise<{ source_name: string; chunks_created: number }> {
  const form = new FormData();
  form.set("text", text);
  if (sourceName) form.set("source_name", sourceName);
  const res = await fetch(apiUrl(`/api/agents/${agentId}/knowledge`), {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}

export async function uploadKnowledgeFile(
  token: string,
  agentId: string,
  file: File
): Promise<{ source_name: string; chunks_created: number }> {
  const form = new FormData();
  form.set("file", file);
  const res = await fetch(apiUrl(`/api/agents/${agentId}/knowledge`), {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}

export async function deleteKnowledgeSource(token: string, agentId: string, sourceName: string): Promise<void> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/knowledge/${encodeURIComponent(sourceName)}`), {
    method: "DELETE",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
}
