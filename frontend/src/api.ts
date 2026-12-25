export type Source = {
  id: string;
  title: string;
  url: string;
  summary: string;
  created: string;
  fetched_at: string;
  dataset_date: string | null;
  source_type?: "book";
  reference_title?: string;
  published_year?: number;
  publisher?: string;
  pdf_page?: number;
  printed_page?: string | null;
  entry_title?: string;
  section?: string;
  rights?: string;
};
export type Answer = {
  answer: string;
  sources: Source[];
  mode: string;
  notice?: string;
  conversation_id?: string | null;
  history_saved?: boolean;
  history_notice?: string;
};
export type Row = {
  name: string;
  value: string;
  unit: string;
  reference: string;
  status?: string;
  difference_from_limit?: string;
  explanation?: string;
  sources?: Source[];
};
export const API = (
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? "http://127.0.0.1:8000" : "")
).replace(/\/$/, "");
let csrfToken = "";
export function setCsrfToken(value: string | null) { csrfToken = value || ""; }
export async function request<T>(
  path: string,
  body?: object | FormData,
): Promise<T> {
  if (!API)
    throw new Error(
      "Backend URL is not configured. Set VITE_API_BASE_URL and rebuild the frontend.",
    );
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 100_000);
  try {
    const response = await fetch(API + path, {
      method: body ? "POST" : "GET",
      credentials: "include",
      body: body
        ? body instanceof FormData
          ? body
          : JSON.stringify(body)
        : undefined,
      headers: {
        ...(body && !(body instanceof FormData) ? {"Content-Type":"application/json"} : {}),
        ...(body && csrfToken ? {"X-CSRF-Token":csrfToken} : {}),
      },
      signal: controller.signal,
      cache: "no-store",
    });
    const data = await response.json().catch(() => null);
    if (!response.ok)
      throw new Error(
        data?.errors?.length ? data.errors.map((e: {field:string;message:string}) => `${e.field}: ${e.message}`).join(" · ") : typeof data?.detail === "string"
          ? data.detail
          : "The request could not be completed. Check your entries and try again.",
      );
    return data;
  } catch (e) {
    if (e instanceof Error && e.name === "AbortError")
      throw new Error(
        "The service is taking longer than expected to wake up. Please try again in a moment.",
      );
    if (e instanceof TypeError)
      throw new Error(
        navigator.onLine
          ? "Could not reach the health service. It may be waking up; please try again in a moment."
          : "You’re offline. The app is available, but questions and report processing need an internet connection.",
      );
    throw e;
  } finally {
    clearTimeout(timer);
  }
}
