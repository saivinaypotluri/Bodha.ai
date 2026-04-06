import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { postAsk } from "@/features/ask/api";

type Msg = { role: "user" | "assistant"; content: string; citations?: string[]; out_of_scope?: boolean };

export function AskPanel({ topicId }: { topicId: string }) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");

  const mut = useMutation({
    mutationFn: () =>
      postAsk(topicId, {
        messages: messages.map((m) => ({ role: m.role, content: m.content })),
        question: input,
      }),
    onSuccess: (res) => {
      setMessages((prev) => [
        ...prev,
        { role: "user", content: input },
        {
          role: "assistant",
          content: res.answer,
          citations: res.citations,
          out_of_scope: res.out_of_scope,
        },
      ]);
      setInput("");
    },
  });

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-4">
      <div className="min-h-[240px] space-y-3 rounded-sketch border-2 border-ink bg-paper p-4" role="log">
        {messages.map((m, i) => (
          <div key={i} className={`font-body ${m.role === "user" ? "text-right" : ""}`}>
            <p className="whitespace-pre-wrap">{m.content}</p>
            {m.citations && m.citations.length > 0 && (
              <p className="mt-1 text-sm text-ink/70">Sources: {m.citations.join(", ")}</p>
            )}
            {m.out_of_scope && (
              <p className="mt-1 text-sm text-accent-coral">Outside this topic&apos;s materials.</p>
            )}
          </div>
        ))}
      </div>
      <div className="flex gap-2">
        <textarea
          className="sketch-box min-h-[80px] flex-1 resize-none bg-white p-2 font-body"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask something from this topic…"
          disabled={mut.isPending}
        />
        <button
          type="button"
          className="sketch-box self-end bg-accent-sky px-4 py-2 font-body"
          disabled={mut.isPending || !input.trim()}
          onClick={() => mut.mutate()}
        >
          {mut.isPending ? "…" : "Send"}
        </button>
      </div>
    </div>
  );
}
