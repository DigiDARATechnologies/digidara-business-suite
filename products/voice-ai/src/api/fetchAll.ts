import { api } from "./client";

// The list endpoints are paginated (max 500 rows a page, BUG-013). Screens used to
// call them once and got only the newest 100 rows, so counts, tables and lookups
// ("Customer 360", "Edit campaign") silently dropped everything older
// (BUG-004 / BUG-012). This walks every page.
export const PAGE_SIZE = 500;
export const MAX_PAGES = 20; // safety stop: 10,000 rows

export async function fetchAllPages<T>(path: string, params: Record<string, string | number | undefined> = {}): Promise<T[]> {
  const rows: T[] = [];
  for (let page = 0; page < MAX_PAGES; page += 1) {
    const { data } = await api.get<T[]>(path, { params: { ...params, skip: page * PAGE_SIZE, limit: PAGE_SIZE } });
    rows.push(...data);
    if (data.length < PAGE_SIZE) return rows;
  }
  console.warn(`fetchAllPages(${path}): stopped after ${MAX_PAGES * PAGE_SIZE} rows`);
  return rows;
}
