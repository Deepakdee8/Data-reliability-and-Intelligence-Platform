import React, { createContext, useContext, useState } from "react";
import type { Role } from "../types/graph";
import type { AuthHeaders } from "../api/client";

interface AuthContextValue {
  auth: AuthHeaders;
  setRole: (role: Role) => void;
}

const ROLE_DEFAULT_USER: Record<Role, string> = {
  DataOpsEngineer: "maya.dataops@connectedops.dev",
  OperationsLead: "alex.opslead@connectedops.dev",
  ChangeApprover: "priya.approver@connectedops.dev",
  Viewer: "guest.viewer@connectedops.dev",
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [role, setRoleState] = useState<Role>("DataOpsEngineer");
  const auth: AuthHeaders = {
    role,
    user: ROLE_DEFAULT_USER[role],
  };

  const setRole = (nextRole: Role) => {
    setRoleState(nextRole);
  };

  return (
    <AuthContext.Provider value={{ auth, setRole }}>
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
