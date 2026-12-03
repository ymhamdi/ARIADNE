"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type {
  ActorRole,
  AuthSessionDTO,
  OrganizationMembershipDTO,
  UserDTO,
} from "@/lib/types/contracts";

interface ActiveWorkspace {
  role: ActorRole;
  organizationId: string | null;
  organizationName: string | null;
}

interface AuthContextValue {
  user: UserDTO | null;
  accessToken: string | null;
  memberships: OrganizationMembershipDTO[];
  workspace: ActiveWorkspace;
  isReady: boolean;
  login: (emailOrPhone: string, password: string) => Promise<void>;
  register: (payload: {
    email?: string;
    phone?: string;
    password: string;
    display_name: string;
  }) => Promise<void>;
  logout: () => void;
  selectWorkspace: (role: ActorRole, organizationId?: string | null, organizationName?: string | null) => void;
  getApiContext: () => ApiClientContext;
}

const STORAGE_KEY = "waselcare_session_v1";

const AuthContext = createContext<AuthContextValue | null>(null);

export function routeForRole(role: ActorRole): string {
  switch (role) {
    case "patient":
      return "/patient/dashboard";
    case "caregiver":
      return "/caregiver/dashboard";
    case "clinician":
      return "/doctor/dashboard";
    case "clinic_staff":
      return "/clinic/dashboard";
    case "pharmacist":
      return "/pharmacy/dashboard";
    default:
      return "/context";
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserDTO | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [memberships, setMemberships] = useState<OrganizationMembershipDTO[]>([]);
  const [workspace, setWorkspace] = useState<ActiveWorkspace>({
    role: "patient",
    organizationId: null,
    organizationName: null,
  });
  const [isReady, setIsReady] = useState(false);

  useEffect(() => {
    try {
      const raw = window.sessionStorage.getItem(STORAGE_KEY);
      if (raw) {
        const saved = JSON.parse(raw) as {
          user: UserDTO;
          accessToken: string;
          memberships: OrganizationMembershipDTO[];
          workspace: ActiveWorkspace;
        };
        setUser(saved.user);
        setAccessToken(saved.accessToken);
        setMemberships(saved.memberships ?? []);
        setWorkspace(saved.workspace ?? { role: "patient", organizationId: null, organizationName: null });
      }
    } catch {
      window.sessionStorage.removeItem(STORAGE_KEY);
    } finally {
      setIsReady(true);
    }
  }, []);

  const persistSession = useCallback(
    (session: AuthSessionDTO, activeWs: ActiveWorkspace) => {
      setUser(session.user);
      setAccessToken(session.access_token);
      setMemberships(session.memberships);
      setWorkspace(activeWs);
      window.sessionStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          user: session.user,
          accessToken: session.access_token,
          memberships: session.memberships,
          workspace: activeWs,
        }),
      );
    },
    [],
  );

  const login = useCallback(
    async (emailOrPhone: string, password: string) => {
      const session = await apiRequest<AuthSessionDTO>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email_or_phone: emailOrPhone, password }),
      });
      const defaultWs: ActiveWorkspace =
        session.memberships.length > 0
          ? {
              role: session.memberships[0].role,
              organizationId: session.memberships[0].organization_id,
              organizationName: session.memberships[0].organization_name,
            }
          : { role: "patient", organizationId: null, organizationName: null };
      persistSession(session, defaultWs);
    },
    [persistSession],
  );

  const register = useCallback(
    async (payload: {
      email?: string;
      phone?: string;
      password: string;
      display_name: string;
    }) => {
      const session = await apiRequest<AuthSessionDTO>("/auth/register", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      persistSession(session, {
        role: "patient",
        organizationId: null,
        organizationName: null,
      });
    },
    [persistSession],
  );

  const logout = useCallback(() => {
    setUser(null);
    setAccessToken(null);
    setMemberships([]);
    setWorkspace({ role: "patient", organizationId: null, organizationName: null });
    window.sessionStorage.removeItem(STORAGE_KEY);
  }, []);

  const selectWorkspace = useCallback(
    (role: ActorRole, organizationId: string | null = null, organizationName: string | null = null) => {
      const next: ActiveWorkspace = { role, organizationId, organizationName };
      setWorkspace(next);
      if (user && accessToken) {
        window.sessionStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({ user, accessToken, memberships, workspace: next }),
        );
      }
    },
    [accessToken, memberships, user],
  );

  const getApiContext = useCallback(
    (): ApiClientContext => ({
      accessToken,
      activeRole: workspace.role,
      organizationId: workspace.organizationId,
    }),
    [accessToken, workspace.organizationId, workspace.role],
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        memberships,
        workspace,
        isReady,
        login,
        register,
        logout,
        selectWorkspace,
        getApiContext,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
