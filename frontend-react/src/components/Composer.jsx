import React, { useState } from "react";

export default function Composer({ connected, micOn, status, onSend, onToggleMic }) {
  const [val, setVal] = useState("");
  const submit = () => {
    if (val.trim()) {
      onSend(val);
      setVal("");
    }
  };
  return (
    <div className="composer">
      {status && <div className="status">{status}</div>}
      <div className="row">
        <button
          className={"mic " + (micOn ? "on" : "")}
          onClick={onToggleMic}
          title="Mic on/off"
        >
          {micOn ? "⏹" : "🎙️"}
        </button>
        <input
          value={val}
          onChange={(e) => setVal(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && submit()}
          placeholder={micOn ? "Sun raha hoon… ya yahan likho" : "Business ke baare me poochho…"}
          disabled={!connected}
        />
        <button className="send" onClick={submit} disabled={!connected || !val.trim()}>
          ➤
        </button>
      </div>
      {micOn && <div className="mic-hint">🎙️ Bolo aur ruk jao — main khud samajh jaunga (auto-stop)</div>}
    </div>
  );
}
