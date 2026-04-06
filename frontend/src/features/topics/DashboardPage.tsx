import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { topicKeys } from "@/constants/queryKeys";
import { fetchTopics } from "@/features/topics/api";
import { useAuthStore } from "@/stores/authStore";

export default function DashboardPage() {
  const user = useAuthStore((s) => s.user);
  const { data, isLoading, error } = useQuery({
    queryKey: topicKeys.all,
    queryFn: fetchTopics,
  });

  if (isLoading) {
    return <div className="p-8 font-display text-2xl">Loading topics…</div>;
  }
  if (error) {
    return <div className="p-8 text-accent-coral">Could not load topics.</div>;
  }

  return (
    <div className="mx-auto max-w-3xl p-8">
      <header className="mb-8 flex items-center justify-between">
        <h1 className="font-display text-4xl">Your topics</h1>
        {user?.role === "admin" && (
          <Link to="/admin" className="sketch-box bg-accent-lavender px-4 py-2 font-body">
            Admin
          </Link>
        )}
      </header>
      <ul className="flex flex-col gap-4">
        {data?.map((t) => (
          <li key={t.id}>
            <Link
              to={`/topics/${t.id}`}
              className="sketch-box block bg-paper px-4 py-3 font-body text-xl hover:bg-accent-yellow/20"
            >
              {t.name}
            </Link>
          </li>
        ))}
      </ul>
      {data?.length === 0 && (
        <p className="font-body text-lg text-ink/70">No topics yet. Ask an admin to grant access.</p>
      )}
    </div>
  );
}
