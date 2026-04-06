import { useState } from "react";
import { useParams } from "react-router-dom";
import { AskPanel } from "@/features/ask/AskPanel";
import { LearnPanel } from "@/features/learn/LearnPanel";
import { PomodoroWidget } from "@/features/pomodoro/PomodoroWidget";
import { QuizPanel } from "@/features/quiz/QuizPanel";
import { ResourcePanel } from "@/features/resources/ResourcePanel";
import type { Mode } from "@/types";

const modes: { id: Mode; label: string; color: string }[] = [
  { id: "ask", label: "Ask", color: "bg-accent-sky/40" },
  { id: "learn", label: "Learn", color: "bg-accent-mint/40" },
  { id: "quiz", label: "Quiz", color: "bg-accent-coral/40" },
];

export default function TopicWorkspacePage() {
  const { topicId } = useParams<{ topicId: string }>();
  const [mode, setMode] = useState<Mode>("ask");

  if (!topicId) {
    return null;
  }

  return (
    <div className="flex min-h-screen">
      <aside className="w-64 border-r-2 border-ink bg-paper p-4">
        <ResourcePanel topicId={topicId} />
      </aside>
      <main className="relative flex flex-1 flex-col">
        <header className="flex flex-wrap items-center justify-between gap-4 border-b-2 border-ink bg-cream px-6 py-4">
          <h1 className="font-display text-3xl">Topic workspace</h1>
          <nav className="flex gap-2" aria-label="Mode">
            {modes.map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setMode(m.id)}
                className={`sketch-box px-4 py-2 font-body ${mode === m.id ? m.color : "bg-white"}`}
              >
                {m.label}
              </button>
            ))}
          </nav>
          <PomodoroWidget topicId={topicId} />
        </header>
        <div className="flex-1 overflow-auto p-6">
          {mode === "ask" && <AskPanel topicId={topicId} />}
          {mode === "learn" && <LearnPanel topicId={topicId} />}
          {mode === "quiz" && <QuizPanel topicId={topicId} />}
        </div>
      </main>
    </div>
  );
}
