import { Fragment, useMemo, useState } from "react";
import { api } from "../api";
import type { Ctx } from "../App";
import type { Result } from "../types";
import { StatusPill } from "./Links";

export default function Run({ ctx }: { ctx: Ctx }) {
  const { links, setLinks, params, results, setResults, job, startRun, resume, retryFailed, setError } = ctx;
  const [busy, setBusy] = useState(false);
  const [openRow, setOpenRow] = useState<string | null>(null);
  const pending = links.filter((l) => l.status === "Pending");
  const failed = links.filter((l) => l.status === "Failed");
  const active = !!job && (job.status === "running" || job.status === "queued");
  const paused = job?.status === "paused";
  const selected = params.filter((p) => p.selected);

  // results in link order, then results whose link was cleared
  const ordered: Result[] = useMemo(() => {
    const seen = new Set<string>();
    const out: Result[] = [];
    for (const l of links) if (results[l.shortcode]) { out.push(results[l.shortcode]); seen.add(l.shortcode); }
    for (const [k, r] of Object.entries(results)) if (!seen.has(k)) out.push(r);
    return out;
  }, [links, results]);
  const totalCost = ordered.reduce((s, r) => s + (r.cost_usd || 0), 0);

  const act = async (fn: () => Promise<void>) => {
    setBusy(true); setError("");
    try { await fn(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const run = () => act(async () => {
    setLinks((ls) => ls.map((l) => (l.status === "Pending" ? { ...l, error: "" } : l)));
    await startRun(pending.map((l) => l.url));
  });
  const download = () => act(async () => {
    const blob = await api.excel(params, ordered);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `Insta Reel Results ${new Date().toISOString().slice(0, 10)}.xlsx`;
    a.click();
    URL.revokeObjectURL(a.href);
  });
  const pct = job && job.total ? Math.round((job.done / job.total) * 100) : 0;

  return (
    <div className="space-y-4">
      <div className="card space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="font-semibold">Run</h2>
          <span className="text-sm text-stone-600">{pending.length} pending · {failed.length} failed · {selected.length} parameters ticked</span>
          <div className="ml-auto flex gap-2">
            <button className="btn btn-primary" disabled={busy || active || !pending.length || !selected.length} onClick={run}>▶ Run</button>
            <button className="btn" disabled={busy || !paused} onClick={() => act(resume)}>⏯ Resume</button>
            <button className="btn" disabled={busy || active || !failed.length} onClick={() => act(retryFailed)}>↻ Retry failed</button>
          </div>
        </div>
        <p className="text-xs text-stone-500">One reel at a time with a 5–10 s pause between reels. Roughly 2–6 minutes per reel on the free Space; keep this tab open to watch progress (the run continues on the backend either way).</p>
        {job && (
          <div className="space-y-2">
            <div className="h-2 overflow-hidden rounded bg-stone-200"><div className="h-full bg-green-700 transition-all" style={{ width: `${pct}%` }} /></div>
            <p className="text-sm">
              {active && job.current ? <><b>Reel {job.current_index} of {job.total}</b> · <span className="break-all">{job.current}</span> · {job.step}…</>
                : active ? (job.message || "Starting…")
                : paused ? <span className="text-red-800"><b>Paused:</b> {job.message}</span>
                : <>Finished {job.done} of {job.total}.</>}
            </p>
            <p className="text-xs text-stone-600">API cost this run ≈ ${job.cost_usd.toFixed(3)}
              {!active && <> · {job.temp_empty ? "🗑️ Temp folder empty – no media kept." : "⚠️ Temp folder is not empty on the backend."}</>}</p>
          </div>
        )}
      </div>

      <div className="card space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="font-semibold">Results ({ordered.length})</h2>
          <span className="text-xs text-stone-500">Total API cost ≈ ${totalCost.toFixed(3)}</span>
          <div className="ml-auto flex gap-2">
            <button className="btn btn-primary" disabled={busy || !ordered.length} onClick={download}>⬇ Download Excel</button>
            <button className="btn btn-danger" disabled={!ordered.length} onClick={() => { if (confirm("Delete all saved results from this browser?")) setResults({}); }}>Clear results</button>
          </div>
        </div>
        {ordered.length === 0 ? <p className="text-sm text-stone-500">No results yet – add links, tick parameters, then click Run.</p> : (
          <div className="max-h-[70vh] overflow-auto">
            <table className="min-w-full">
              <thead className="sticky top-0"><tr>
                <th className="th">S.No</th><th className="th">Link</th>
                {selected.map((p) => <th key={p.key} className="th min-w-32">{p.name}</th>)}
                <th className="th">Status</th><th className="th">Confidence</th><th className="th min-w-64">Notes</th><th className="th">Collected on</th>
              </tr></thead>
              <tbody>
                {ordered.map((r, i) => (
                  <Fragment key={r.shortcode}>
                    <tr className="cursor-pointer hover:bg-green-50" onClick={() => setOpenRow(openRow === r.shortcode ? null : r.shortcode)}>
                      <td className="td">{i + 1}</td>
                      <td className="td whitespace-nowrap"><a className="text-green-800 hover:underline" href={r.link} target="_blank" rel="noreferrer" title={r.link} onClick={(e) => e.stopPropagation()}>{r.shortcode || r.link}</a></td>
                      {selected.map((p) => <td key={p.key} className="td">{String(r.values?.[p.name] ?? "")}</td>)}
                      <td className="td"><StatusPill s={r.status} /></td>
                      <td className="td">{r.confidence}</td>
                      <td className="td text-xs">{r.notes}</td>
                      <td className="td whitespace-nowrap">{r.collected_on}</td>
                    </tr>
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {openRow && results[openRow] && (() => { const r = results[openRow]; return (
          <div className="grid gap-4 rounded-md border border-stone-200 bg-stone-50 p-3 lg:grid-cols-2">
            <div>
              <div className="mb-1 flex items-center"><h3 className="text-sm font-semibold">Evidence – {r.shortcode}</h3>
                <button className="btn ml-auto px-2 py-0.5 text-xs" onClick={() => setOpenRow(null)}>Close</button></div>
              <table className="w-full"><tbody>{(r.evidence || []).map((e, k) => (
                <tr key={k}><td className="td w-40 font-medium">{e[0]}</td><td className="td w-40">{e[1]}</td><td className="td text-xs">{e[2]}</td></tr>))}
              </tbody></table>
            </div>
            <div>
              <h3 className="mb-1 text-sm font-semibold">Transcript</h3>
              <pre className="max-h-[32rem] overflow-auto whitespace-pre-wrap rounded bg-white p-2 text-xs">{r.transcript || "(none)"}</pre>
            </div>
          </div>); })()}
        {ordered.length > 0 && !openRow && <p className="text-xs text-stone-500">Click a row to see its evidence and transcript.</p>}
      </div>
    </div>
  );
}
