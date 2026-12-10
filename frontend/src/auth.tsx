import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { authApi, tokenStore } from "./api/client";

interface AuthState {
  loading: boolean;
  authEnabled: boolean;
  setupRequired: boolean;
  username: string | null;
  signIn: (username: string, password: string) => Promise<void>;
  signOut: () => void;
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [loading, setLoading] = useState(true);
  const [authEnabled, setAuthEnabled] = useState(true);
  const [setupRequired, setSetupRequired] = useState(false);
  const [username, setUsername] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    const status = await authApi.status();
    setAuthEnabled(status.auth_enabled);
    setSetupRequired(status.setup_required);
    if (!status.auth_enabled) {
      setUsername("local");
    } else if (tokenStore.get() && !status.setup_required) {
      try {
        setUsername((await authApi.me()).username);
      } catch {
        tokenStore.clear();
        setUsername(null);
      }
    } else {
      setUsername(null);
    }
  }, []);

  useEffect(() => {
    refresh().finally(() => setLoading(false));
    const onUnauthorized = () => setUsername(null);
    window.addEventListener("autologik:unauthorized", onUnauthorized);
    return () => window.removeEventListener("autologik:unauthorized", onUnauthorized);
  }, [refresh]);

  const signIn = useCallback(async (user: string, password: string) => {
    const res = setupRequired ? await authApi.setup(user, password) : await authApi.login(user, password);
    tokenStore.set(res.access_token);
    setSetupRequired(false);
    setUsername(res.username);
  }, [setupRequired]);

  const signOut = useCallback(() => {
    tokenStore.clear();
    setUsername(null);
  }, []);

  return (
    <Ctx.Provider value={{ loading, authEnabled, setupRequired, username, signIn, signOut }}>{children}</Ctx.Provider>
  );
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth outside AuthProvider");
  return v;
}
