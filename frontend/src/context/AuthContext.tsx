import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import {
  REFRESH_STORAGE_KEY,
  TOKEN_STORAGE_KEY,
  WORKSPACE_STORAGE_KEY,
} from "@/services/apiClient";
import { authApi, connectionsApi, workspacesApi } from "@/services/endpoints";
import type { DatabaseConnection, TokenResponse, User, Workspace } from "@/types/api";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  workspaces: Workspace[];
  activeWorkspaceId: string | null;
  connections: DatabaseConnection[];
  activeConnectionId: string | null;
  setActiveWorkspaceId: (id: string) => void;
  setActiveConnectionId: (id: string | null) => void;
  applySession: (tokens: TokenResponse) => Promise<void>;
  refreshContext: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

const CONN_STORAGE_KEY = "querylens_connection_id";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceIdState] = useState<string | null>(
    localStorage.getItem(WORKSPACE_STORAGE_KEY)
  );
  const [connections, setConnections] = useState<DatabaseConnection[]>([]);
  const [activeConnectionId, setActiveConnectionIdState] = useState<string | null>(
    localStorage.getItem(CONN_STORAGE_KEY)
  );

  const loadWorkspaceAndConnections = useCallback(async () => {
    const wsList = await workspacesApi.list();
    setWorkspaces(wsList);

    let currentWs = localStorage.getItem(WORKSPACE_STORAGE_KEY);
    if (!currentWs || !wsList.some((w) => w.id === currentWs)) {
      currentWs = wsList[0]?.id ?? null;
      if (currentWs) {
        localStorage.setItem(WORKSPACE_STORAGE_KEY, currentWs);
      } else {
        localStorage.removeItem(WORKSPACE_STORAGE_KEY);
      }
    }
    setActiveWorkspaceIdState(currentWs);

    if (currentWs) {
      const conns = await connectionsApi.list();
      setConnections(conns);
      const savedConn = localStorage.getItem(CONN_STORAGE_KEY);
      if (savedConn && conns.some((c) => c.id === savedConn)) {
        setActiveConnectionIdState(savedConn);
      } else {
        const nextConn = conns[0]?.id ?? null;
        setActiveConnectionIdState(nextConn);
        if (nextConn) localStorage.setItem(CONN_STORAGE_KEY, nextConn);
        else localStorage.removeItem(CONN_STORAGE_KEY);
      }
    } else {
      setConnections([]);
      setActiveConnectionIdState(null);
    }
  }, []);

  const refreshContext = useCallback(async () => {
    const token = localStorage.getItem(TOKEN_STORAGE_KEY);
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await authApi.me();
      setUser(me);
      await loadWorkspaceAndConnections();
    } catch {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
      localStorage.removeItem(REFRESH_STORAGE_KEY);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, [loadWorkspaceAndConnections]);

  useEffect(() => {
    void refreshContext();
  }, [refreshContext]);

  const applySession = async (tokens: TokenResponse) => {
    localStorage.setItem(TOKEN_STORAGE_KEY, tokens.access_token);
    localStorage.setItem(REFRESH_STORAGE_KEY, tokens.refresh_token);
    setUser(tokens.user);
    await loadWorkspaceAndConnections();
  };

  const setActiveWorkspaceId = (id: string) => {
    localStorage.setItem(WORKSPACE_STORAGE_KEY, id);
    localStorage.removeItem(CONN_STORAGE_KEY);
    setActiveWorkspaceIdState(id);
    setActiveConnectionIdState(null);
    queryClient.clear();
    void loadWorkspaceAndConnections();
  };

  const setActiveConnectionId = (id: string | null) => {
    if (id) localStorage.setItem(CONN_STORAGE_KEY, id);
    else localStorage.removeItem(CONN_STORAGE_KEY);
    setActiveConnectionIdState(id);
  };

  const logout = async () => {
    try {
      await authApi.logout();
    } catch {
      // Ignore network errors during logout
    }
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    localStorage.removeItem(REFRESH_STORAGE_KEY);
    localStorage.removeItem(WORKSPACE_STORAGE_KEY);
    localStorage.removeItem(CONN_STORAGE_KEY);
    setUser(null);
    setWorkspaces([]);
    setConnections([]);
    setActiveWorkspaceIdState(null);
    setActiveConnectionIdState(null);
    queryClient.clear();
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        workspaces,
        activeWorkspaceId,
        connections,
        activeConnectionId,
        setActiveWorkspaceId,
        setActiveConnectionId,
        applySession,
        refreshContext,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
