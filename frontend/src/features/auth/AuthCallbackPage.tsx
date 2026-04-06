import { useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuthStore } from "@/stores/authStore";

export default function AuthCallbackPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const setAccessToken = useAuthStore((s) => s.setAccessToken);
  const setUser = useAuthStore((s) => s.setUser);

  useEffect(() => {
    const token = params.get("access_token");
    const redirect = params.get("redirect") || "/app";
    const userRaw = params.get("user");
    if (token) {
      setAccessToken(token);
      if (userRaw) {
        try {
          const u = JSON.parse(decodeURIComponent(userRaw)) as {
            id: string;
            email: string;
            name: string | null;
            role: "admin" | "user";
          };
          setUser(u);
        } catch {
          setUser(null);
        }
      }
      navigate(redirect, { replace: true });
    } else {
      navigate("/login", { replace: true });
    }
  }, [navigate, params, setAccessToken, setUser]);

  return (
    <div className="flex min-h-screen items-center justify-center font-display text-2xl">Signing in…</div>
  );
}
