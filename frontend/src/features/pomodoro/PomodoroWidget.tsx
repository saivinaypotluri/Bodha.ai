import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";

type Phase = "focus" | "break";

export function PomodoroWidget({ topicId }: { topicId: string }) {
  const [phase, setPhase] = useState<Phase>("focus");
  const [secondsLeft, setSecondsLeft] = useState(25 * 60);
  const [running, setRunning] = useState(false);
  const [music, setMusic] = useState<"off" | "brown" | "lofi" | "rain">("off");
  const ctxRef = useRef<AudioContext | null>(null);
  const nodesRef = useRef<AudioNode[]>([]);

  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => {
      setSecondsLeft((s) => {
        if (s <= 1) {
          setRunning(false);
          void logPomodoro(topicId, phase);
          playChime();
          return phase === "focus" ? 5 * 60 : 25 * 60;
        }
        return s - 1;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [running, phase, topicId]);

  useEffect(() => {
    if (music === "off" || !running) {
      stopAudio();
      return;
    }
    startAudio(music);
    return () => stopAudio();
  }, [music, running]);

  function stopAudio() {
    nodesRef.current.forEach((n) => {
      try {
        (n as AudioScheduledSourceNode).stop?.();
      } catch {
        /* ignore */
      }
    });
    nodesRef.current = [];
  }

  function startAudio(mode: "brown" | "lofi" | "rain") {
    const ctx = ctxRef.current ?? new AudioContext();
    ctxRef.current = ctx;
    const gain = ctx.createGain();
    gain.gain.value = 0.08;
    gain.connect(ctx.destination);
    if (mode === "brown") {
      const bufferSize = 2 * ctx.sampleRate;
      const buffer = ctx.createBuffer(1, bufferSize, ctx.sampleRate);
      const data = buffer.getChannelData(0);
      let last = 0;
      for (let i = 0; i < bufferSize; i++) {
        const white = Math.random() * 2 - 1;
        last = (last + 0.02 * white) / 1.02;
        data[i] = last * 3.5;
      }
      const src = ctx.createBufferSource();
      src.buffer = buffer;
      src.loop = true;
      src.connect(gain);
      src.start();
      nodesRef.current.push(src);
    } else if (mode === "lofi") {
      const freqs = [261.63, 329.63, 392.0];
      freqs.forEach((f) => {
        const osc = ctx.createOscillator();
        osc.type = "sine";
        osc.frequency.value = f;
        osc.connect(gain);
        osc.start();
        nodesRef.current.push(osc);
      });
    } else {
      const bufferSize = 2 * ctx.sampleRate;
      const buffer = ctx.createBuffer(1, bufferSize, ctx.sampleRate);
      const data = buffer.getChannelData(0);
      for (let i = 0; i < bufferSize; i++) {
        data[i] = Math.random() * 2 - 1;
      }
      const src = ctx.createBufferSource();
      src.buffer = buffer;
      src.loop = true;
      const bp = ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.frequency.value = 800;
      src.connect(bp);
      bp.connect(gain);
      src.start();
      nodesRef.current.push(src);
    }
  }

  function playChime() {
    const ctx = ctxRef.current ?? new AudioContext();
    ctxRef.current = ctx;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.frequency.value = 880;
    g.gain.value = 0.1;
    osc.connect(g);
    g.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.15);
  }

  const mm = String(Math.floor(secondsLeft / 60)).padStart(2, "0");
  const ss = String(secondsLeft % 60).padStart(2, "0");

  return (
    <div className="sketch-box flex flex-wrap items-center gap-2 bg-white px-3 py-2 font-body text-sm">
      <span aria-live="polite">
        {phase} {mm}:{ss}
      </span>
      <button type="button" className="underline" onClick={() => setRunning((r) => !r)}>
        {running ? "Pause" : "Start"}
      </button>
      <select
        className="border border-ink bg-transparent"
        value={music}
        onChange={(e) => setMusic(e.target.value as typeof music)}
        aria-label="Background sound"
      >
        <option value="off">Silent</option>
        <option value="brown">Brown</option>
        <option value="lofi">Lo-fi</option>
        <option value="rain">Rain</option>
      </select>
      <button
        type="button"
        className="text-xs underline"
        onClick={() => setPhase((p) => (p === "focus" ? "break" : "focus"))}
      >
        Toggle phase
      </button>
    </div>
  );
}

async function logPomodoro(topicId: string, sessionType: Phase) {
  try {
    await api.post("/pomodoro/log", {
      topic_id: topicId,
      session_type: sessionType,
      duration_minutes: sessionType === "focus" ? 25 : 5,
    });
  } catch {
    /* ignore */
  }
}
