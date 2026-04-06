import { api } from "@/lib/api";

type Envelope<T> = { success: boolean; data: T };

export async function fetchUsers(): Promise<{ id: string; email: string; role: string }[]> {
  const { data } = await api.get<Envelope<{ id: string; email: string; role: string }[]>>("/admin/users");
  return data.data;
}

export async function createTopic(body: { name: string }): Promise<{ id: string }> {
  const { data } = await api.post<Envelope<{ id: string }>>("/admin/topics", body);
  return data.data;
}

export async function assignTopicUser(topicId: string, userId: string): Promise<void> {
  await api.post(`/admin/topics/${topicId}/users`, { user_id: userId });
}

export async function fetchSystemConfig(): Promise<Record<string, unknown>> {
  const { data } = await api.get<Envelope<Record<string, unknown>>>("/admin/config");
  return data.data;
}

export async function updateSystemConfig(values: Record<string, unknown>): Promise<void> {
  await api.patch("/admin/config", values);
}
