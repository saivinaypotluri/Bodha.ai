import { Link } from "react-router-dom";

export default function ForbiddenPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 p-6">
      <h1 className="font-display text-4xl">Not allowed</h1>
      <p className="font-body text-lg">You do not have access to this page.</p>
      <Link to="/app" className="text-accent-coral underline">
        Back to app
      </Link>
    </div>
  );
}
