const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export async function fetchUrls() {
  const response = await fetch(`${API_BASE}/urls`);
  if (!response.ok) {
    throw new Error("Failed to fetch monitored URLs");
  }
  return response.json();
}

export async function addUrl(url) {
  const response = await fetch(`${API_BASE}/urls`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || "Failed to add URL");
  }
  return response.json();
}

export async function removeUrl(id) {
  const response = await fetch(`${API_BASE}/urls/${id}`, { method: "DELETE" });
  if (!response.ok) {
    throw new Error("Failed to remove URL");
  }
}
