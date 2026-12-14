export async function api(path: string, body?: object, method = body ? "POST" : "GET") {
  const file = body instanceof FormData;
  const res = await fetch(`http://localhost:8000${path}`, {
    method, credentials: "include",
    headers: body && !file ? { "Content-Type": "application/json" } : undefined,
    body: file ? body : body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "failed");
  return data;
}
