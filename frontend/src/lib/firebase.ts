// Firebase Auth bootstrap. The web config is injected at container startup into
// window.__APP_CONFIG__ (see public/env-config.js / docker-entrypoint.sh). In
// local dev without that config, auth is disabled and the panel runs on mocks.
import { initializeApp, type FirebaseApp } from 'firebase/app';
import {
  getAuth,
  GoogleAuthProvider,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
  type Auth,
  type User,
} from 'firebase/auth';

const runtime = typeof window !== 'undefined' ? window.__APP_CONFIG__ : undefined;

const firebaseConfig = {
  apiKey: runtime?.firebaseApiKey ?? '',
  authDomain: runtime?.firebaseAuthDomain ?? '',
  projectId: runtime?.firebaseProjectId ?? '',
};

/** True when a real Firebase config was injected (cloud). Local dev without it
 *  bypasses auth so the dashboard stays usable on mock data. */
export const firebaseEnabled = Boolean(firebaseConfig.apiKey);

const app: FirebaseApp | null = firebaseEnabled ? initializeApp(firebaseConfig) : null;
export const auth: Auth | null = app ? getAuth(app) : null;
const googleProvider = new GoogleAuthProvider();

export function loginEmail(email: string, password: string): Promise<unknown> {
  if (!auth) return Promise.reject(new Error('Firebase no está configurado'));
  return signInWithEmailAndPassword(auth, email, password);
}

export function loginGoogle(): Promise<unknown> {
  if (!auth) return Promise.reject(new Error('Firebase no está configurado'));
  return signInWithPopup(auth, googleProvider);
}

export function logout(): Promise<void> {
  return auth ? signOut(auth) : Promise.resolve();
}

export function subscribe(cb: (user: User | null) => void): () => void {
  if (!auth) {
    cb(null);
    return () => {};
  }
  return onAuthStateChanged(auth, cb);
}

export async function getIdToken(): Promise<string | null> {
  return auth?.currentUser ? auth.currentUser.getIdToken() : null;
}
