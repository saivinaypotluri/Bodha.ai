import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { fetchModuleContent, fetchModules, gradeMiniQuiz } from "@/features/learn/api";
import { useAuthStore } from "@/stores/authStore";

export function LearnPanel({ topicId }: { topicId: string }) {
  const userId = useAuthStore((s) => s.user?.id ?? "anon");
  const storageKey = `${userId}:${topicId}:modules`;
  const [unlocked, setUnlocked] = useState(0);
  const [selectedModule, setSelectedModule] = useState<string | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});

  useEffect(() => {
    const raw = localStorage.getItem(storageKey);
    if (raw) {
      const n = Number(raw);
      if (!Number.isNaN(n)) setUnlocked(n);
    }
  }, [storageKey]);

  const { data: modules } = useQuery({
    queryKey: ["learn", "modules", topicId],
    queryFn: () => fetchModules(topicId),
  });

  const modQuery = useQuery({
    queryKey: ["learn", "module", topicId, selectedModule],
    queryFn: () => fetchModuleContent(topicId, selectedModule!),
    enabled: !!selectedModule,
  });

  const gradeMut = useMutation({
    mutationFn: () =>
      gradeMiniQuiz(topicId, selectedModule!, [
        { question_id: "q1", answer: answers.q1 ?? "" },
        { question_id: "q2", answer: answers.q2 ?? "" },
        { question_id: "q3", answer: answers.q3 ?? "" },
      ]),
    onSuccess: (res) => {
      if (res.passed) {
        const idx = modules?.findIndex((m) => m.id === selectedModule) ?? -1;
        if (idx >= 0) {
          const next = Math.max(unlocked, idx + 1);
          setUnlocked(next);
          localStorage.setItem(storageKey, String(next));
        }
        setSelectedModule(null);
        setAnswers({});
      }
    },
  });

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <h2 className="font-display text-3xl">Learn</h2>
      <ol className="space-y-2">
        {modules?.map((m, i) => (
          <li key={m.id}>
            <button
              type="button"
              disabled={i > unlocked}
              className={`sketch-box w-full text-left px-4 py-2 font-body ${
                i > unlocked ? "opacity-40" : "bg-paper"
              }`}
              onClick={() => setSelectedModule(m.id)}
            >
              {i + 1}. {m.title}
            </button>
          </li>
        ))}
      </ol>
      {modQuery.data && (
        <div className="sketch-box space-y-4 bg-paper p-4">
          <article className="prose font-body whitespace-pre-wrap">{modQuery.data.content}</article>
          <section>
            <h3 className="font-display text-xl">Mini quiz</h3>
            {modQuery.data.mini_quiz.map((q) => (
              <div key={q.id} className="mt-2">
                <p className="font-body">{q.question}</p>
                <input
                  className="mt-1 w-full border-b-2 border-ink bg-transparent font-body"
                  value={answers[q.id] ?? ""}
                  onChange={(e) => setAnswers((a) => ({ ...a, [q.id]: e.target.value }))}
                />
              </div>
            ))}
            <button
              type="button"
              className="mt-4 sketch-box bg-accent-mint px-4 py-2 font-body"
              onClick={() => gradeMut.mutate()}
              disabled={gradeMut.isPending}
            >
              Submit module quiz
            </button>
          </section>
        </div>
      )}
    </div>
  );
}
