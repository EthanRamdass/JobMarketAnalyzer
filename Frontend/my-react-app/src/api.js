// Vite (development) and nginx (Docker) both pass /api on to Flask
const API_URL = "/api";

async function readJson(res) {
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null) {
    throw new Error(data?.error || `the server answered ${res.status}. Is the backend running?`);
  }
  return data;
}

export async function getJobs({ skill = "", q = "", location = "", page = 0, per_page = 50 } = {}) {
  const params = new URLSearchParams({ skill, q, location, page, per_page });
  return readJson(await fetch(`${API_URL}/jobs?${params}`));
}

export async function fetchJobs(query = "Software Engineer", location = "New York, NY", results_wanted = 50) {
  return readJson(await fetch(`${API_URL}/scrape`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, location, results_wanted })
  }));
}
