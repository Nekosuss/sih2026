import { useEffect, useRef, useState } from "react";
import type { CommodityData } from "../types";

interface MemoCardProps {
  data: CommodityData;
}

type ExportState = "idle" | "loading" | "ready";

export function MemoCard({ data }: MemoCardProps) {
  const [exportState, setExportState] = useState<ExportState>("idle");
  const timers = useRef<number[]>([]);

  useEffect(() => {
    return () => {
      timers.current.forEach(clearTimeout);
    };
  }, []);

  function handleExport() {
    setExportState("loading");
    const t1 = window.setTimeout(() => {
      setExportState("ready");
      const t2 = window.setTimeout(() => setExportState("idle"), 1800);
      timers.current.push(t2);
    }, 700);
    timers.current.push(t1);
  }

  const buttonLabel =
    exportState === "loading"
      ? "Generating…"
      : exportState === "ready"
      ? "✓ Advisory ready (demo)"
      : "Export advisory PDF";

  return (
    <section className="panel memo-card" aria-labelledby="memoTitle">
      <div className="memo-head">
        <div className="memo-seal">DCA</div>
        <div>
          <div className="memo-title">Intervention advisory</div>
          <div className="memo-sub" id="memoTitle">
            Buffer stock recommendation
          </div>
        </div>
      </div>
      <div className="memo-body">
        <p>{data.memoBody}</p>
        <div className="memo-figures">
          <div className="memo-figure">
            <span className="fig-num">{data.memoQty}</span>
            <span className="fig-label">Suggested release</span>
          </div>
          <div className="memo-figure">
            <span className="fig-num">{data.memoWindow}</span>
            <span className="fig-label">Intervention window</span>
          </div>
        </div>
        <button className="memo-btn" onClick={handleExport}>
          {buttonLabel}
        </button>
      </div>
    </section>
  );
}
