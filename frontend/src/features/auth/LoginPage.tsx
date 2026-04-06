import { useSearchParams } from "react-router-dom";

export default function LoginPage() {
  const [params] = useSearchParams();
  const redirect = params.get("redirect") || "/app";
  const apiBase = import.meta.env.VITE_API_URL || "";
  const loginUrl = `${apiBase}/api/v1/auth/google/login?redirect=${encodeURIComponent(redirect)}`;

  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-6 p-6">
      <h1 className="font-display text-5xl text-ink">Bodha LMS</h1>
      <p className="max-w-md text-center font-body text-lg">Sign in with Google to continue.</p>
      <a
        href={loginUrl}
        className="sketch-box bg-accent-sky px-6 py-3 font-body text-lg text-ink transition hover:opacity-90"
      >
        Continue with Google
      </a>
    </div>
  );
}
