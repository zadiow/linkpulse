import React, { createContext, useContext, useState } from 'react';
import { setSession as setStoreSession, clearSession as clearStoreSession } from '../store/sessionStore';

export interface AuthUser {
  id: string;
  firstName: string;
  lastName: string;
  email: string;
  username?: string;
}

interface StoredAccount extends AuthUser {
  password: string;
}

interface SignupPayload {
  firstName: string;
  lastName: string;
  email: string;
  password: string;
}

interface LoginPayload {
  email: string;
  password: string;
}

interface AuthResult {
  ok: boolean;
  error?: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  isAuthenticated: boolean;
  login: (payload: LoginPayload) => Promise<AuthResult>;
  signup: (payload: SignupPayload) => Promise<AuthResult>;
  logout: () => void;
}

const ACCOUNTS_KEY = 'linkpulse_mock_accounts';
const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true';

function readStoredAccounts(): StoredAccount[] {
  try {
    const raw = localStorage.getItem(ACCOUNTS_KEY);
    return raw ? (JSON.parse(raw) as StoredAccount[]) : [];
  } catch {
    return [];
  }
}

function extractErrorMessage(err: unknown, fallback: string): string {
  const response = (err as { response?: { data?: { detail?: unknown } } })?.response;
  const detail = response?.data?.detail;
  if (typeof detail === 'string' && detail.trim()) {
    return detail;
  }
  if (!response) {
    return 'Cannot reach the LinkPulse server. Make sure the backend is running.';
  }
  return fallback;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(() => readSessionUser());

  const persistSession = (nextUser: AuthUser | null) => {
    setUser(nextUser);
    if (nextUser) {
      localStorage.setItem(SESSION_KEY, JSON.stringify(nextUser));
      setStoreSession({ user: nextUser, token: `mock_token_${nextUser.id}` });
    } else {
      localStorage.removeItem(SESSION_KEY);
      clearStoreSession();
    }
  };

  const signup = async (payload: SignupPayload): Promise<AuthResult> => {
    const normalizedEmail = payload.email.trim().toLowerCase();
    const accounts = readStoredAccounts();

  useEffect(() => {
    if (USE_MOCK || !token || token.startsWith('mock_token_')) {
      return;
    }
    let cancelled = false;
    apiClient
      .get('/auth/me')
      .then(({ data }) => {
        if (cancelled || !data) return;
        const current = getSession().user as AuthUser | null;
        const merged: AuthUser =
          current && current.id === data.id
            ? { ...data, firstName: current.firstName || data.firstName, lastName: current.lastName ?? data.lastName }
            : data;
        const prevJson = JSON.stringify(current);
        const nextJson = JSON.stringify(merged);
        if (prevJson !== nextJson) {
          setStoreSession({ user: merged, token });
        }
      })
      .catch(() => {
        // Invalid or expired tokens are cleared by the API client's 401 interceptor.
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  const signup = async (payload: SignupPayload): Promise<AuthResult> => {
    if (USE_MOCK) {
      const normalizedEmail = payload.email.trim().toLowerCase();
      const accounts = readStoredAccounts();
      if (accounts.some((acc) => acc.email.toLowerCase() === normalizedEmail)) {
        return { ok: false, error: 'An account with this email already exists.' };
      }
      const newAccount: StoredAccount = {
        id: `usr_${Date.now()}`,
        firstName: payload.firstName.trim(),
        lastName: payload.lastName.trim(),
        email: normalizedEmail,
        password: payload.password,
      };
      localStorage.setItem(ACCOUNTS_KEY, JSON.stringify([...accounts, newAccount]));
      setStoreSession({
        user: {
          id: newAccount.id,
          firstName: newAccount.firstName,
          lastName: newAccount.lastName,
          email: newAccount.email,
        },
        token: `mock_token_${newAccount.id}`,
      });
      return { ok: true };
    }

    try {
      const { data } = await apiClient.post('/auth/register', {
        firstName: payload.firstName.trim(),
        lastName: payload.lastName.trim(),
        email: payload.email.trim().toLowerCase(),
        password: payload.password,
      });
      setStoreSession({ user: data.user, token: data.access_token });
      return { ok: true };
    } catch (err) {
      return {
        ok: false,
        error: extractErrorMessage(err, 'Unable to create your account. Please try again.'),
      };
    }
  };

  const login = async (payload: LoginPayload): Promise<AuthResult> => {
    if (USE_MOCK) {
      const normalizedEmail = payload.email.trim().toLowerCase();
      const matched = readStoredAccounts().find(
        (acc) => acc.email.toLowerCase() === normalizedEmail && acc.password === payload.password
      );
      if (!matched) {
        return { ok: false, error: 'Invalid email or password.' };
      }
      setStoreSession({
        user: {
          id: matched.id,
          firstName: matched.firstName,
          lastName: matched.lastName,
          email: matched.email,
        },
        token: `mock_token_${matched.id}`,
      });
      return { ok: true };
    }

    try {
      const { data } = await apiClient.post('/auth/login', {
        email: payload.email.trim().toLowerCase(),
        password: payload.password,
      });
      setStoreSession({ user: data.user, token: data.access_token });
      return { ok: true };
    } catch (err) {
      return {
        ok: false,
        error: extractErrorMessage(err, 'Invalid email or password.'),
      };
    }
  };

  const logout = () => {
    clearStoreSession();
  };

  return (
    <AuthContext.Provider
      value={{
        user: (user as AuthUser | null) ?? null,
        isAuthenticated,
        login,
        signup,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
