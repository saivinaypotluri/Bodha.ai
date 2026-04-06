import { api } from "@/lib/api";
import type { Difficulty } from "@/types";

type Envelope<T> = { success: boolean; data: T };

export async function generateQuiz(
  topicId: string,
  body: { difficulty: Difficulty; question_count: number }
): Promise<{ session_id: string; questions: { id: string; question: string; type: string }[] }> {
  const { data } = await api.post<
    Envelope<{ session_id: string; questions: { id: string; question: string; type: string }[] }>
  >(`/topics/${topicId}/quiz/generate`, body);
  return data.data;
}

export async function submitQuizAnswer(
  topicId: string,
  sessionId: string,
  body: { question_id: string; answer: string }
): Promise<{ is_correct: boolean; correct_answer: string; citation: string | null }> {
  const { data } = await api.post<
    Envelope<{ is_correct: boolean; correct_answer: string; citation: string | null }>
  >(`/topics/${topicId}/quiz/sessions/${sessionId}/answer`, body);
  return data.data;
}

export async function completeQuiz(topicId: string, sessionId: string): Promise<{ score: number }> {
  const { data } = await api.post<Envelope<{ score: number }>>(
    `/topics/${topicId}/quiz/sessions/${sessionId}/complete`,
    {}
  );
  return data.data;
}
