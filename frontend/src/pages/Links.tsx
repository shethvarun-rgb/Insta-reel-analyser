import { useState } from "react";
import { api } from "../api";
import type { Ctx } from "../App";
import type { LinkItem } from "../types";

const COLORS: Record<string, string> = {
  Pending: "bg-stone-100 text-stone-700", Running: "bg-amber-100 text-amber-800", Complete: "bg-green-100 text-green-800",
  Partial: "bg-lime-100 text-lime-800", Failed: "bg-red-100 text-red-800", "Not a reel": "bg-sky-100 text-sky-800",
};

export function StatusPill({ s }: { s: string }) {
  return <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${COLORS[s] || "bg-stone-100"}`}>{s}</span>;
}

export default function Links({ ctx }: { ctx: Ctx }) {
  const { links, setLinks, setError } = ctx;
  const [text, setText] = useState("");
  const [rerun, setRerun] = useState(false);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const merge = (r: { items: Omit<LinkItem, "status">[]; invalid: string[]; duplicates: number }) => {
    let added = 0, again = 0, skipped = 0;
    const out = [...links];
    for (const it of r.items) {
      const i = out.findIndex((l) => l.shortcode === it.shortcode);
      if (i < 0) { out.push({ ...it, status: "Pending" }); added++; }
      else if (rerun && out[i].status !== "Pending" && out[i].status !== "Running") { out[i] = { ...out[i], status: "Pending", error: "" }; again++; }
      else skipped++;
    }
    setLinks(out);
    setMsg([
      `Added ${added} link(s).`, again ? `${again} set to run again.` : "",
      r.duplicates ? `Removed ${r.duplicates} duplicate(s).` : "",
      skipped ? `Skipped ${skipped} already in the list (tick "Re-run" to process again).` : "",
      r.invalid.length ? `Not Instagram reel links: ${r.invalid.slice(0, 5).join(", ")}${r.invalid.length > 5 ? "…" : ""}` : "",
    ].filter(Boolean).join(" "));
  };

  const add = async () => {
    setBusy(true); setError(""); setMsg("");
    try { merge(await api.parseLinks(text.split(/\r?\n/))); setText(""); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  };
  const upload = async (f: File | undefined) => {
    if (!f) return;
    setBusy(true); setError(""); setMsg("");
    try { merge(await api.linksXlsx(f)); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  };
  const done = links.filter((l) => ["Complete", "Partial", "Not a reel"].includes(l.status)).length;

  return (
    <div className="grid gap-4 lg:grid-cols-[2fr_3fr]">
      <div className="card space-y-3">
        <h2 className="font-semibold">Add links</h2>
        <textarea className="input h-40 font-mono text-xs" placeholder={"https://www.instagram.com/reel/XXXXXXXXXXX/\n(one link per line)"}
          value={text} onChange={(e) => setText(e.target.value)} />
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={rerun} onChange={(e) => setRerun(e.target.checked)} /> Re-run links that were already processed
        </label>
        <div className="flex flex-wrap items-center gap-2">
          <button className="btn btn-primary" disabled={busy || !text.trim()} onClick={add}>Add</button>
          <label className="btn cursor-pointer">Upload Excel (.xlsx)
            <input type="file" accept=".xlsx" className="hidden" onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} />
          </label>
        </div>
        <p className="text-xs text-stone-500">Excel: links are read from a "Reel Link" column (Data sheet first), or any cell containing an Instagram link.</p>
        {msg && <p className="rounded bg-green-50 p-2 text-sm text-green-900">{msg}</p>}
      </div>
      <div className="card">
        <div className="mb-2 flex items-center gap-2">
          <h2 className="font-semibold">Saved links ({links.length})</h2>
          <button className="btn ml-auto" disabled={!done} onClick={() => setLinks((ls) => ls.filter((l) => !["Complete", "Partial", "Not a reel"].includes(l.status)))}>Clear done</button>
        </div>
        {links.length === 0 ? <p className="text-sm text-stone-500">No links yet.</p> : (
          <div className="max-h-[60vh] overflow-auto">
            <table className="w-full"><thead><tr><th className="th">#</th><th className="th">Link</th><th className="th">Status</th><th className="th"></th></tr></thead>
              <tbody>{links.map((l, i) => (
                <tr key={l.shortcode}>
                  <td className="td text-stone-400">{i + 1}</td>
                  <td className="td break-all"><a className="text-green-800 hover:underline" href={l.url} target="_blank" rel="noreferrer">{l.original}</a>
                    {l.error && <div className="mt-1 text-xs text-red-700">{l.error}</div>}</td>
                  <td className="td"><StatusPill s={l.status} /></td>
                  <td className="td"><button className="btn btn-danger" disabled={l.status === "Running"}
                    onClick={() => setLinks((ls) => ls.filter((x) => x.shortcode !== l.shortcode))}>Remove</button></td>
                </tr>))}
              </tbody></table>
          </div>)}
      </div>
    </div>
  );
}
