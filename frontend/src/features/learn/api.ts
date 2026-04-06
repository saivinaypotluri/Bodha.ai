import { api } from "@/lib/api";

type Envelope<T> = { success: boolean; data: T };

export async function fetchModules(topicId: string): Promise<{ id: string; title: string }[]> {
  const { data } = await api.get<Envelope<{ id: string; title: string }[]>>(`/topics/${topicId}/learn/modules`);
  return data.data;
}

export async function fetchModuleContent(
  topicId: string,
  moduleId: string
): Promise<{ content: string; mini_quiz: { id: string; question: string }[] }> {
  const { data } = await api.get<
    Envelope<{ content: string; mini_quiz: { id: string; question: string }[] }>
  >(`/topics/${topicId}/learn/modules/${moduleId}`);
  return data.data;
}

export async function gradeMiniQuiz(
  topicId: string,
  moduleId: string,
  answers: { question_id: string; answer: string }[]
): Promise<{ passed: boolean }> {
  const { data } = await api.post<Envelope<{ passed: boolean }>>(
    `/topics/${topicId}/learn/modules/${moduleId}/quiz`,
    { answers }
  );
  return data.data;
}
