import React, { useEffect, useRef, useState, useCallback } from "react";
import { WS_URL } from "./config.js";
import { MicVAD } from "./vad.js";
import Message from "./components/Message.jsx";
import Composer from "./components/Composer.jsx";
import Orb from "./components/Orb.jsx";

const SESSION = "web-" + Math.floor(Math.random() * 1e6);

export default function App() {
  const [messages, setMessages] = useState([]);
  const [connected, setConnected] = useState(false);
  const [voiceOn, setVoiceOn] = useState(false); // speak replies?
  const [micOn, setMicOn] = useState(false);
  const [phase, setPhase] = useState("idle"); // idle | listening | thinking | speaking
  const [status, setStatus] = useState("");

  const wsRef = useRef(null);
  const vadRef = useRef(null);
  const audioRef = useRef(null);
  const idRef = useRef(0);
  const asstRef = useRef(null);
  const userRef = useRef(null);
  const scrollRef = useRef(null);
  const handlerRef = useRef(null); // always-latest event handler (avoids stale closure)
  const micOnRef = useRef(false); // latest micOn for use inside callbacks
  const phaseRef = useRef("idle");

  useEffect(() => {
    micOnRef.current = micOn;
  }, [micOn]);
  useEffect(() => {
    phaseRef.current = phase;
  }, [phase]);

  // ---- message helpers ----
  const pushMsg = (msg) => {
    const id = ++idRef.current;
    setMessages((m) => [...m, { id, ...msg }]);
    return id;
  };
  const patch = (id, fn) =>
    setMessages((m) =>
      m.map((x) => (x.id === id ? { ...x, ...(typeof fn === "function" ? fn(x) : fn) } : x))
    );

  const startTurn = (userText) => {
    userRef.current = pushMsg({ role: "user", text: userText || "" });
    asstRef.current = pushMsg({
      role: "assistant",
      text: "",
      steps: [],
      sql: "",
      intent: "",
      streaming: true,
    });
  };

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  // ---- audio playback + barge-in ----
  const stopAudio = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
      if (micOnRef.current) setPhase("listening");
    }
  }, []);

  const playAudio = (b64, fmt) => {
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    const blob = new Blob([bytes], { type: fmt === "wav" ? "audio/wav" : "audio/mpeg" });
    const a = new Audio(URL.createObjectURL(blob));
    audioRef.current = a;
    setPhase("speaking");
    a.onended = () => {
      audioRef.current = null;
      setPhase(micOnRef.current ? "listening" : "idle");
    };
    a.play().catch(() => {});
  };

  // ---- event handling ----
  const handleEvent = (ev) => {
    const aid = asstRef.current;
    switch (ev.type) {
      case "transcript":
        patch(userRef.current, { text: ev.text || "(kuch sunai nahi diya)" });
        break;
      case "step":
        setPhase("thinking");
        setStatus(ev.label);
        patch(aid, (x) => ({ steps: [...x.steps, { kind: "step", text: ev.label }] }));
        break;
      case "intent":
        patch(aid, (x) => ({ intent: ev.intent, steps: [...x.steps, { kind: "intent", text: ev.intent }] }));
        break;
      case "sql":
        patch(aid, { sql: ev.sql });
        break;
      case "token":
        patch(aid, (x) => ({ text: x.text + ev.text }));
        break;
      case "answer":
        patch(aid, { text: ev.text });
        break;
      case "audio":
        playAudio(ev.b64, ev.format);
        break;
      case "tts_error":
        break;
      case "done":
        break;
      case "end":
        patch(aid, { streaming: false });
        setStatus("");
        if (phaseRef.current !== "speaking") setPhase(micOnRef.current ? "listening" : "idle");
        break;
      case "error":
        patch(aid, (x) => ({ text: x.text || "⚠️ " + ev.message, streaming: false }));
        break;
      default:
        break;
    }
  };
  handlerRef.current = handleEvent; // refresh every render -> ws always uses latest

  // ---- websocket (set up once; uses handlerRef for latest handler) ----
  useEffect(() => {
    let stop = false;
    const connect = () => {
      const ws = new WebSocket(WS_URL);
      ws.binaryType = "arraybuffer";
      ws.onopen = () => setConnected(true);
      ws.onclose = () => {
        setConnected(false);
        if (!stop) setTimeout(connect, 1500);
      };
      ws.onmessage = (e) => handlerRef.current?.(JSON.parse(e.data));
      wsRef.current = ws;
    };
    connect();
    return () => {
      stop = true;
      wsRef.current?.close();
    };
  }, []);

  // ---- send ----
  const sendText = (q) => {
    if (!q.trim() || !connected) return;
    startTurn(q);
    setPhase("thinking");
    wsRef.current.send(JSON.stringify({ mode: "text", question: q, session_id: SESSION, speak: voiceOn }));
  };

  const sendVoice = (blob) => {
    if (!connected) return;
    startTurn(""); // transcript fills the user bubble
    setPhase("thinking");
    wsRef.current.send(JSON.stringify({ mode: "voice", session_id: SESSION, speak: true }));
    wsRef.current.send(blob);
  };

  // ---- mic toggle ----
  const toggleMic = async () => {
    if (micOn) {
      vadRef.current?.stop();
      vadRef.current = null;
      setMicOn(false);
      setPhase("idle");
      return;
    }
    const vad = new MicVAD({
      onUtterance: (blob) => sendVoice(blob),
      onSpeechStart: () => stopAudio(), // barge-in
    });
    try {
      await vad.start();
    } catch (e) {
      setStatus("Mic permission chahiye");
      return;
    }
    vadRef.current = vad;
    setMicOn(true);
    setPhase("listening");
  };

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <div className="logo">V</div>
          <div>
            <div className="title">Vyapaar Co-Pilot</div>
            <div className="subtitle">Voice-first business assistant</div>
          </div>
        </div>
        <div className="right">
          <button
            className={"toggle " + (voiceOn ? "on" : "")}
            onClick={() => setVoiceOn((v) => !v)}
            title="Voice reply on/off"
          >
            {voiceOn ? "🔊 Voice ON" : "🔇 Voice OFF"}
          </button>
          <span className="conn">
            <span className={"dot " + (connected ? "ok" : "bad")} />
            {connected ? "Connected" : "Connecting…"}
          </span>
        </div>
      </header>

      <div className="chat" ref={scrollRef}>
        {messages.length === 0 && (
          <div className="welcome">
            <Orb phase={phase} />
            <h2>Namaste 👋 Main aapka Vyapaar Co-Pilot hoon</h2>
            <p>Business ke baare me kuch bhi poochho — type karo ya 🎙️ mic on karke bolo.</p>
            <div className="chips">
              {["Top 5 customers bata", "Business ka status", "Sabse zyada profit kis brand ne diya", "Total outstanding kitna hai"].map(
                (c) => (
                  <button key={c} className="chip" onClick={() => sendText(c)}>
                    {c}
                  </button>
                )
              )}
            </div>
          </div>
        )}
        {messages.map((m) => (
          <Message key={m.id} m={m} />
        ))}
      </div>

      <Composer
        connected={connected}
        micOn={micOn}
        phase={phase}
        status={status}
        onSend={sendText}
        onToggleMic={toggleMic}
      />
    </div>
  );
}
