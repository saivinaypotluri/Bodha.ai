import { api } from "@/lib/api";

type Envelope<T> = { success: boolean; data: T };

export async function postAsk(
  topicId: string,
  body: { messages: { role: string; content: string }[]; question: string }
): Promise<{ answer: string; citations: string[]; out_of_scope: boolean }> {
  const { data } = await api.post<Envelope<{ answer: string; citations: string[]; out_of_scope: boolean }>>(
    `/topics/${topicId}/ask`,
    body
  );
  return data.data;
}
