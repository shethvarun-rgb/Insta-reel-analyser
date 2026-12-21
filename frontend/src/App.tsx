import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, getPassword, setPassword } from "./api";
import { useStored } from "./store";
import type { Job, LinkItem, Param, Result, Settings } from "./types";
import Login from "./pages/Login";
import Links from "./pages/Links";
import Parameters from "./pages/Parameters";
import Run from "./pages/Run";
import SettingsPage from "./pages/Settings";

const TABS = ["Links", "Parameters", "Run & Results", "Settings"] as const;
type Tab = (typeof TABS)[number];

export interface Ctx {
  links: LinkItem[];
  setLinks: React.Dispatch<React.SetStateAction<LinkItem[]>>;
  params: Param[];
  setParams: React.Dispatch<React.SetStateAction<Param[]>>;
  settings: Settings;
  setSettings: React.Dispatch<React.SetStateAction<Settings>>;
  results: Record<string, Result>;
  setResults: React.Dispatch<React.SetStateAction<Record<string, Result>>>;
  job: Job | null;
  jobId: string;
  error: string;
  setError: (e: string) => void;
  startRun: (lines: string[]) => Promise<void>;
  resume: () => Promise<void>;
  retryFailed: () => Promise<void>;
  defaults: { parameters: Param[]; settings: Settings } | null;
}

const EMPTY_SETTINGS: Settings = { believability_many: 5, believability_some: 2, min_comments: 8, known_products: [], skincare_brands: [] };

export default function App() {
  const [authed, setAuthed] = useState(!!getPassword());
  const [tab, setTab] = useState<Tab>("Links");
  const [links, setLinks] = useStored<LinkItem[]>("links", []);
  const [params, setParams] = useStored<Param[]>("params", []);
  const [settings, setSettings] = useStored<Settings>("settings", EMPTY_SETTINGS);
  const [results, setResults] = useStored<Record<string, Result>>("results", {});
  const [jobId, setJobId] = useStored<string>("jobId", "");
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState("");
  const [defaults, setDefaults] = useState<Ctx["defaults"]>(null);
  const timer = useRef<number | undefined>(undefined);

  // first login: load the default parameters/settings from the backend
  useEffect(() => {
    if (!authed) return;
    api.defaults().then((d) => {
      setDefaults(d);
      setParams((p) => (p.length ? p : d.parameters));
      setSettings((s) => (s.known_products.length ? { ...d.settings, ...s } : d.settings));
    }).catch((e: ApiError) => {
      if (e.message === "Wrong password.") { setPassword(""); setAuthed(false); }
      else setError(e.message);
    });
  }, [authed]); // eslint-disable-line react-hooks/exhaustive-deps

  // apply a job snapshot to links + results
  const applyJob = useCallback((j: Job) => {
    setJob(j);
    const byCode = new Map(j.items.map((it) => [it.shortcode, it]));
    setLinks((ls) => ls.map((l) => {
      const it = byCode.get(l.shortcode);
      if (!it) return l;
      return { ...l, status: it.status, error: it.result && (it.status === "Failed" || it.status === "Not a reel") ? it.result.notes : "" };
    }));
    const fresh = j.items.filter((it) => it.result);
    if (fresh.length) setResults((r) => {
      const n = { ...r };
      for (const it of fresh) n[it.shortcode] = { ...(it.result as Result), shortcode: it.shortcode };
      return n;
    });
  }, [setLinks, setResults]);

  // poll the current job every 2 s while it is active
  const poll = useCallback(async () => {
    if (!jobId) return;
    try {
      const j: Job = await api.job(jobId);
      applyJob(j);
      setError("");
      if (j.status === "queued" || j.status === "running") timer.current = window.setTimeout(poll, 2000);
    } catch (e) {
      const msg = (e as Error).message;
      setError(msg);
      if (msg.startsWith("This run is no longer")) {
        // Space restarted: anything that was running goes back to Pending (results already saved stay)
        setLinks((ls) => ls.map((l) => (l.status === "Running" ? { ...l, status: "Pending" } : l)));
        setJobId("");
        setJob(null);
      } else {
        timer.current = window.setTimeout(poll, 5000);
      }
    }
  }, [jobId, applyJob, setLinks, setJobId]);

  useEffect(() => {
    if (!authed || !jobId) return;
    window.clearTimeout(timer.current);
    poll();
    return () => window.clearTimeout(timer.current);
  }, [authed, jobId, poll]);

  const startRun = async (lines: string[]) => {
    setError("");
    const r = await api.createJob(lines, params, settings);
    setJob(null);
    setJobId(r.id);
  };
  const resume = async () => { if (jobId) { await api.resume(jobId); poll(); } };
  const retryFailed = async () => {
    if (jobId && job) { await api.retryFailed(jobId); poll(); return; }
    // no backend job (e.g. after a restart): re-run the failed links as a new job
    const failed = links.filter((l) => l.status === "Failed");
    if (failed.length) {
      setLinks((ls) => ls.map((l) => (l.status === "Failed" ? { ...l, status: "Pending", error: "" } : l)));
      await startRun(failed.map((l) => l.url));
    }
  };

  if (!authed) return <Login onDone={() => setAuthed(true)} />;

  const ctx: Ctx = { links, setLinks, params, setParams, settings, setSettings, results, setResults, job, jobId,
    error, setError, startRun, resume, retryFailed, defaults };
  const running = job && (job.status === "running" || job.status === "queued");

  return (
    <div className="mx-auto max-w-7xl p-4">
      <header className="mb-4 flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-bold text-green-900">🎬 Insta Reel Analyser</h1>
        {running && <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs text-amber-800">Running {job!.done}/{job!.total}</span>}
        {job?.mock && <span className="rounded bg-red-600 px-2 py-0.5 text-xs font-bold text-white">MOCK MODE – Claude not called (testing only)</span>}
        <button className="btn ml-auto" onClick={() => { setPassword(""); setAuthed(false); }}>Log out</button>
      </header>
      <nav className="mb-4 flex gap-1 border-b border-stone-200">
        {TABS.map((t, i) => (
          <button key={t} onClick={() => setTab(t)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm font-medium ${tab === t ? "border-green-800 text-green-900" : "border-transparent text-stone-500 hover:text-stone-800"}`}>
            {i + 1} · {t}
          </button>
        ))}
      </nav>
      {error && <div className="mb-4 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}
      {tab === "Links" && <Links ctx={ctx} />}
      {tab === "Parameters" && <Parameters ctx={ctx} />}
      {tab === "Run & Results" && <Run ctx={ctx} />}
      {tab === "Settings" && <SettingsPage ctx={ctx} />}
    </div>
  );
}
