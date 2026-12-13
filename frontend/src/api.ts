const BASE = "/api/v1";

export async function get<T>(path: string): Promise<T> {
  const resp = await fetch(BASE + path);
  if (!resp.ok) throw new Error(await errorText(resp));
  return resp.json();
}

export async function send<T>(path: string, method: "POST" | "PATCH" | "DELETE", body?: unknown): Promise<T> {
  const resp = await fetch(BASE + path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!resp.ok) throw new Error(await errorText(resp));
  return resp.json();
}

async function errorText(resp: Response): Promise<string> {
  try {
    const data = await resp.json();
    const detail = data.detail;
    if (typeof detail === "string") return detail;
    if (detail) return detail.message || JSON.stringify(detail);
    return JSON.stringify(data);
  } catch {
    return resp.status + " " + resp.statusText;
  }
}

export function fmt(iso?: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("zh-CN", {
    month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
    timeZone: "Asia/Shanghai",
  });
}

export function shortId(id?: string | null): string {
  if (!id) return "—";
  return id.slice(0, 8);
}
