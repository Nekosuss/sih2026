import { useEffect, useRef, useState } from "react";
import type { CommodityData } from "../types";
import { fetchAdvisoryPdf } from "../services/api";

interface MemoCardProps {
  data: CommodityData;
}

type ExportState = "idle" | "loading" | "ready" | "error";

export function MemoCard({ data }: MemoCardProps) {
  const [exportState, setExportState] = useState<ExportState>("idle");
  const timers = useRef<number[]>([]);

  useEffect(() => {
    return () => {
      timers.current.forEach(clearTimeout);
    };
  }, []);

  async function handleExport() {
    setExportState("loading");
    try {
      const blob = await fetchAdvisoryPdf(data.key);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${data.key}-advisory.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);

      setExportState("ready");
      const t = window.setTimeout(() => setExportState("idle"), 1800);
      timers.current.push(t);
    } catch {
      setExportState("error");
      const t = window.setTimeout(() => setExportState("idle"), 2200);
      timers.current.push(t);
    }
  }

  const buttonLabel = {
    idle: "Export advisory PDF",
    loading: "Generating…",
    ready: "✓ Advisory downloaded",
    error: "Couldn't generate PDF — retry",
  }[exportState];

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
        <button className="memo-btn" onClick={handleExport} disabled={exportState === "loading"}>
          {buttonLabel}
        </button>
      </div>
    </section>
  );
}
