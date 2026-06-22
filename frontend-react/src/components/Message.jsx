import React, { useState } from "react";

export default function Message({ m }) {
  if (m.role === "user") {
    return (
      <div className="msg user">
        <div className="bubble">{m.text || "…"}</div>
      </div>
    );
  }
  return <Assistant m={m} />;
}

function Assistant({ m }) {
  const [open, setOpen] = useState(true);
  const hasTrace = m.steps?.length > 0 || m.sql;
  return (
    <div className="msg assistant">
      <div className="avatar">V</div>
      <div className="content">
        {hasTrace && (
          <div className="agent">
            <button className="agent-head" onClick={() => setOpen((o) => !o)}>
              <span className="spark">⚡</span> Agent workflow
              {m.intent && <em>· {m.intent}</em>}
              <span className="caret">{open ? "▾" : "▸"}</span>
            </button>
            {open && (
              <div className="agent-body">
                {m.steps.map((s, i) => (
                  <div key={i} className={"trace " + s.kind}>
                    <span className="ic">{s.kind === "intent" ? "🧠" : "•"}</span>
                    {s.kind === "intent" ? `Intent: ${s.text}` : s.text}
                  </div>
                ))}
                {m.sql && (
                  <pre className="sql">
                    <span className="ic">⚙️</span> {m.sql}
                  </pre>
                )}
              </div>
            )}
          </div>
        )}
        <div className="answer">
          {m.text}
          {m.streaming && <span className="cursor">▋</span>}
        </div>
      </div>
    </div>
  );
}
