const BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
export async function growthApi(path, method = "GET", body, signal) {
  const response = await fetch(`${BASE}/api/growth${path}`, {
    method,
    signal,
    headers: {
      Authorization: `Bearer ${localStorage.getItem("token")}`,
      "Content-Type": "application/json",
    },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw Error(
      "Unexpected service response. Refresh before retrying a change.",
    );
  }
  if (!response.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : Array.isArray(data.detail)
          ? "Check the required fields and try again."
          : "Could not complete the request",
    );
  return data;
}
