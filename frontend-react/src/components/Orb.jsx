import React from "react";

export default function Orb({ phase }) {
  return (
    <div className={"orb " + (phase || "idle")}>
      <div className="orb-core" />
    </div>
  );
}
