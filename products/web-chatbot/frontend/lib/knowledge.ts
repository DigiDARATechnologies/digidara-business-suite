export type KnowledgeSource = {
  source_name: string;
  chunk_count: number;
  /** Used by every channel's agent of this business, not just this one. */
  is_shared: boolean;
  /** false = a shared source that belongs to another channel's agent (managed there). */
  owned: boolean;
  origin_channel: string | null;
};

export type UploadResult = { source_name: string; chunks_created: number; replaced: boolean };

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
  sourceName: string,
  isShared = false
): Promise<UploadResult> {
  const form = new FormData();
  form.set("text", text);
  if (sourceName) form.set("source_name", sourceName);
  form.set("is_shared", String(isShared));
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
  file: File,
  isShared = false
): Promise<UploadResult> {
  const form = new FormData();
  form.set("file", file);
  form.set("is_shared", String(isShared));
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

export async function setKnowledgeShared(token: string, agentId: string, sourceName: string, isShared: boolean): Promise<KnowledgeSource> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/knowledge/${encodeURIComponent(sourceName)}`), {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ is_shared: isShared }),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}

export async function reindexKnowledge(token: string, agentId: string): Promise<Record<string, number>> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/knowledge/reindex`), {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return (await res.json()).sources;
}
