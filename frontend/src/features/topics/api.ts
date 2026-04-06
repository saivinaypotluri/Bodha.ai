import { api } from "@/lib/api";

export type Topic = { id: string; name: string; description: string | null };

type Envelope<T> = { success: boolean; data: T };

export async function fetchTopics(): Promise<Topic[]> {
  const { data } = await api.get<Envelope<Topic[]>>("/topics");
  return data.data;
}
