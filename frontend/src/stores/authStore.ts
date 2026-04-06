import { create } from "zustand";

type Role = "admin" | "user";

type AuthState = {
  accessToken: string | null;
  user: { id: string; email: string; name: string | null; role: Role } | null;
  setAccessToken: (t: string | null) => void;
  setUser: (u: AuthState["user"]) => void;
  clear: () => void;
};

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  setAccessToken: (accessToken) => set({ accessToken }),
  setUser: (user) => set({ user }),
  clear: () => set({ accessToken: null, user: null }),
}));
