import { useState } from "react";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { AlertOctagon, Layers, ShieldCheck, Upload } from "lucide-react";
import { listSubmissions } from "./api/client";
import { HitlConsoleView } from "./components/HitlConsoleView";
import { IntakeTraceView } from "./components/IntakeTraceView";
import { TriageQueueView } from "./components/TriageQueueView";

type TabKey = "intake" | "queue" | "hitl";

const queryClient = new QueryClient();

function WorkbenchShell() {
  const [activeTab, setActiveTab] = useState<TabKey>("intake");

  const { data: allSubs } = useQuery({
    queryKey: ["submissions", "ALL"],
    queryFn: () => listSubmissions(),
    refetchInterval: 5000,
  });

  const items = allSubs?.items || [];
  const hitlCount = items.filter((i) => i.final_status === "HITL_EXCEPTION").length;
  const autoCount = items.filter((i) => i.disposition === "AUTO_QUOTE").length;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Top Bar */}
      <header className="border-b border-slate-800 bg-slate-950/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sky-500/15 text-sky-400 ring-1 ring-sky-500/30">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-white">
                Commercial Property Underwriting Triage Engine
              </h1>
              <p className="text-xs text-slate-400">
                LangGraph Bounded-Retry Pipeline · Gemma 4 / Flash-Lite · Deterministic COPE Authority
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3 text-xs">
            <div className="rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5">
              Total: <span className="font-bold text-white">{items.length}</span>
            </div>
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-emerald-300">
              Auto-Quote: <span className="font-bold">{autoCount}</span>
            </div>
            <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-rose-300">
              HITL: <span className="font-bold">{hitlCount}</span>
            </div>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="mx-auto flex max-w-7xl gap-2 px-6 pb-3">
          <button
            onClick={() => setActiveTab("intake")}
            className={`flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              activeTab === "intake"
                ? "bg-sky-500 text-slate-950"
                : "text-slate-300 hover:bg-slate-900"
            }`}
          >
            <Upload className="h-3.5 w-3.5" />
            Intake & Live SSE Trace
          </button>
          <button
            onClick={() => setActiveTab("queue")}
            className={`flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              activeTab === "queue"
                ? "bg-sky-500 text-slate-950"
                : "text-slate-300 hover:bg-slate-900"
            }`}
          >
            <Layers className="h-3.5 w-3.5" />
            Triage Queue & COPE Drawer
          </button>
          <button
            onClick={() => setActiveTab("hitl")}
            className={`flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              activeTab === "hitl"
                ? "bg-rose-500 text-white"
                : "text-slate-300 hover:bg-slate-900"
            }`}
          >
            <AlertOctagon className="h-3.5 w-3.5" />
            HITL Exception Console ({hitlCount})
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-6">
        {activeTab === "intake" && (
          <IntakeTraceView
            onCompleted={() => {
              queryClient.invalidateQueries({ queryKey: ["submissions"] });
              queryClient.invalidateQueries({ queryKey: ["hitl_exceptions"] });
            }}
          />
        )}
        {activeTab === "queue" && <TriageQueueView />}
        {activeTab === "hitl" && <HitlConsoleView />}
      </main>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <WorkbenchShell />
    </QueryClientProvider>
  );
}
