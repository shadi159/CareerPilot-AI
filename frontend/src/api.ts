export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}
export async function api<T>(path: string, token = '', init: RequestInit = {}): Promise<T> {
  if (!path.startsWith('/api/v1/') || path.startsWith('//')) throw new Error('Invalid API path');
  const headers = new Headers(init.headers);
  if (token) headers.set('Authorization', 'Bearer ' + token);
  if (init.body && !(init.body instanceof FormData)) headers.set('Content-Type','application/json');
  const response = await fetch(path, {...init, headers, credentials:'same-origin',cache:'no-store'});
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    const detail = typeof problem.detail === 'string' ? problem.detail : 'Request failed';
    throw new ApiError(response.status,detail);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
export function safeLink(url: string): string | undefined {
  try {
    const u = new URL(url);
    return u.protocol === 'https:' && !u.username && !u.password ? u.href : undefined;
  } catch { return undefined; }
}
export function jobQuery(location: string, north: boolean, workplace: string, age: string) {
  const params = new URLSearchParams();
  if (location.trim()) params.set('location',location.trim());
  if (north) params.set('region','north_israel');
  if (workplace) params.set('workplace',workplace);
  if (age) params.set('max_age_days',age);
  return params.toString();
}
