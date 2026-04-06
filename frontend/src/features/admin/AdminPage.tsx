import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Navigate } from "react-router-dom";
import { topicKeys } from "@/constants/queryKeys";
import {
  assignTopicUser,
  createTopic,
  fetchSystemConfig,
  fetchUsers,
  updateSystemConfig,
} from "@/features/admin/api";
import { useAuthStore } from "@/stores/authStore";

export default function AdminPage() {
  const user = useAuthStore((s) => s.user);
  const qc = useQueryClient();
  const [topicName, setTopicName] = useState("");
  const [assignTopic, setAssignTopic] = useState("");
  const [assignUser, setAssignUser] = useState("");

  const { data: users } = useQuery({ queryKey: ["admin", "users"], queryFn: fetchUsers });
  const { data: config } = useQuery({ queryKey: ["system_config"], queryFn: fetchSystemConfig });

  const createMut = useMutation({
    mutationFn: () => createTopic({ name: topicName }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: topicKeys.all });
      setTopicName("");
    },
  });

  const assignMut = useMutation({
    mutationFn: () => assignTopicUser(assignTopic, assignUser),
    onSuccess: () => qc.invalidateQueries({ queryKey: topicKeys.all }),
  });

  const configMut = useMutation({
    mutationFn: (patch: Record<string, unknown>) => updateSystemConfig(patch),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["system_config"] }),
  });

  if (user?.role !== "admin") {
    return <Navigate to="/forbidden" replace />;
  }

  return (
    <div className="mx-auto max-w-2xl space-y-8 p-8">
      <h1 className="font-display text-4xl">Admin</h1>
      <section className="sketch-box space-y-2 bg-paper p-4">
        <h2 className="font-display text-2xl">New topic</h2>
        <input
          className="w-full border-b-2 border-ink bg-transparent font-body"
          value={topicName}
          onChange={(e) => setTopicName(e.target.value)}
          placeholder="Topic name"
        />
        <button
          type="button"
          className="sketch-box bg-accent-mint px-4 py-2 font-body"
          onClick={() => createMut.mutate()}
          disabled={!topicName.trim()}
        >
          Create
        </button>
      </section>
      <section className="sketch-box space-y-2 bg-paper p-4">
        <h2 className="font-display text-2xl">Grant topic access</h2>
        <input
          className="w-full border-b-2 border-ink bg-transparent font-body"
          placeholder="Topic ID"
          value={assignTopic}
          onChange={(e) => setAssignTopic(e.target.value)}
        />
        <select
          className="w-full border-2 border-ink bg-white font-body"
          value={assignUser}
          onChange={(e) => setAssignUser(e.target.value)}
        >
          <option value="">Select user</option>
          {users?.map((u) => (
            <option key={u.id} value={u.id}>
              {u.email}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="sketch-box bg-accent-sky px-4 py-2 font-body"
          onClick={() => assignMut.mutate()}
          disabled={!assignTopic || !assignUser}
        >
          Grant access
        </button>
      </section>
      <section className="sketch-box space-y-2 bg-paper p-4">
        <h2 className="font-display text-2xl">System config</h2>
        <pre className="overflow-auto text-xs">{JSON.stringify(config, null, 2)}</pre>
        <button
          type="button"
          className="text-sm underline"
          onClick={() => configMut.mutate({ retrieval_top_k: 5 })}
        >
          Reset top_k to 5
        </button>
      </section>
    </div>
  );
}
