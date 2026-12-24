// Talks to the server.

async function send(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("The server cannot be reached. Please check your connection.");
  }
  if (response.ok) return response;
  const { detail } = await response.json().catch(() => ({}));
  throw new Error(typeof detail === "string" ? detail : "Something went wrong. Please try again.");
}

const post = (path, data) =>
  send(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

export const getSetup = async () => (await send("/api/setup")).json();
export const getSample = async (name) => new File([await (await send(`/static/samples/${name}`)).blob()], name);

export async function readFile(file) {
  const body = new FormData();
  body.append("file", file);
  return (await send("/api/files", { method: "POST", body })).json();
}

export const matchColumns = async (table) => (await post("/api/matches", table)).json();
export const suggestSpecialties = async (words) => (await post("/api/specialties", { words })).json();
export const checkTable = async (table, decisions) => (await post("/api/check", { table, decisions })).json();
export const download = async (kind, table, decisions) =>
  (await post(`/api/download/${kind}`, { table, decisions })).blob();
