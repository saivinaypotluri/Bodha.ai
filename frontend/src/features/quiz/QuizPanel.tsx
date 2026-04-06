import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { completeQuiz, generateQuiz, submitQuizAnswer } from "@/features/quiz/api";
import type { Difficulty } from "@/types";

type Q = { id: string; question: string; type: string };

export function QuizPanel({ topicId }: { topicId: string }) {
  const [difficulty, setDifficulty] = useState<Difficulty>("beginner");
  const [count, setCount] = useState(5);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [questions, setQuestions] = useState<Q[]>([]);
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [score, setScore] = useState<number | null>(null);

  const genMut = useMutation({
    mutationFn: () => generateQuiz(topicId, { difficulty, question_count: count }),
    onSuccess: (res) => {
      setSessionId(res.session_id);
      setQuestions(res.questions);
      setIndex(0);
      setFeedback(null);
      setDone(false);
      setScore(null);
    },
  });

  const submitMut = useMutation({
    mutationFn: () =>
      submitQuizAnswer(topicId, sessionId!, { question_id: questions[index]!.id, answer }),
  });

  const completeMut = useMutation({
    mutationFn: () => completeQuiz(topicId, sessionId!),
    onSuccess: (res) => {
      setDone(true);
      setScore(res.score);
    },
  });

  const current = questions[index];

  async function handleSubmitAnswer() {
    if (!sessionId || !current) return;
    const res = await submitMut.mutateAsync();
    setFeedback(`${res.is_correct ? "Correct" : "Incorrect"}: ${res.correct_answer} (${res.citation ?? ""})`);
    setAnswer("");
    if (index + 1 < questions.length) {
      setIndex((i) => i + 1);
      setFeedback(null);
    } else {
      await completeMut.mutateAsync();
    }
  }

  return (
    <div className="mx-auto max-w-xl space-y-4">
      <h2 className="font-display text-3xl">Quiz</h2>
      {!sessionId && (
        <div className="sketch-box space-y-3 bg-paper p-4 font-body">
          <label className="block">
            Difficulty
            <select
              className="ml-2 border-2 border-ink bg-white"
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value as Difficulty)}
            >
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </label>
          <label className="block">
            Questions
            <input
              type="number"
              min={3}
              max={15}
              className="ml-2 w-20 border-2 border-ink"
              value={count}
              onChange={(e) => setCount(Number(e.target.value))}
            />
          </label>
          <button
            type="button"
            className="sketch-box bg-accent-coral px-4 py-2"
            onClick={() => genMut.mutate()}
            disabled={genMut.isPending}
          >
            Start quiz
          </button>
        </div>
      )}
      {sessionId && !done && current && (
        <div className="sketch-box space-y-3 bg-paper p-4">
          <p className="font-body text-sm">
            Question {index + 1} of {questions.length}
          </p>
          <p className="font-body text-lg">{current.question}</p>
          <input
            className="w-full border-b-2 border-ink bg-transparent font-body"
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
          />
          {feedback && <p className="text-sm text-ink/80">{feedback}</p>}
          <div className="flex gap-2">
            <button
              type="button"
              className="sketch-box bg-accent-sky px-3 py-1"
              disabled={submitMut.isPending || completeMut.isPending || !answer.trim()}
              onClick={() => void handleSubmitAnswer()}
            >
              Submit
            </button>
          </div>
        </div>
      )}
      {done && score !== null && (
        <p className="font-display text-2xl">Finished! Score: {score}</p>
      )}
    </div>
  );
}
