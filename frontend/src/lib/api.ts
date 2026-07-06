// Authenticated fetch against the API. Prepends the API base URL and attaches
// the Firebase ID token as a bearer header when the user is signed in.
import { config } from '../config';
import { getIdToken } from './firebase';

export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const token = await getIdToken();
  const headers = new Headers(init.headers);
  if (token) headers.set('Authorization', `Bearer ${token}`);
  return fetch(`${config.apiBaseUrl}${path}`, { ...init, headers });
}
