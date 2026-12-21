import { useState } from "react";
import { api } from "../api";
import type { Ctx } from "../App";
import type { Mode, Param } from "../types";

const CODE_KEYS = ["length", "angle", "first_appearance", "believability"];

export default function Parameters({ ctx }: { ctx: Ctx }) {
  const { params, setParams, defaults, setError } = ctx;
  const [open, setOpen] = useState<string | null>(null);
  const [msg, setMsg] = useState("");

  const update = (i: number, patch: Partial<Param>) => setParams((ps) => ps.map((p, j) => (j === i ? { ...p, ...patch } : p)));
  const move = (i: number, d: number) => setParams((ps) => {
    const j = i + d;
    if (j < 0 || j >= ps.length) return ps;
    const n = [...ps];
    [n[i], n[j]] = [n[j], n[i]];
    return n;
  });
  const add = () => {
    const key = "custom_" + Date.now().toString(36);
    setParams((ps) => [...ps, { key, name: "New parameter", meaning: "", allowed: "", mode: "ai", list: false, selected: true }]);
    setOpen(key);
  };
  const importXlsx = async (f?: File) => {
    if (!f) return;
    setError("");
    try {
      const r = await api.paramsXlsx(f);
      if (!confirm(`Replace the current ${params.length} parameters with ${r.parameters.length} from the file?`)) return;
      setParams(r.parameters);
      setMsg(`Imported ${r.parameters.length} parameters.`);
    } catch (e) { setError((e as Error).message); }
  };
  const names = params.map((p) => p.name.trim().toLowerCase());
  const dupes = new Set(names.filter((n, i) => names.indexOf(n) !== i));
  const selected = params.filter((p) => p.selected).length;

  return (
    <div className="card space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="font-semibold">Parameters to extract ({selected} of {params.length} ticked)</h2>
        <div className="ml-auto flex flex-wrap gap-2">
          <button className="btn" onClick={() => setParams((ps) => ps.map((p) => ({ ...p, selected: true })))}>Tick all</button>
          <button className="btn" onClick={() => setParams((ps) => ps.map((p) => ({ ...p, selected: false })))}>Untick all</button>
          <button className="btn" onClick={add}>+ Add parameter</button>
          <label className="btn cursor-pointer">Import Parameters .xlsx
            <input type="file" accept=".xlsx" className="hidden" onChange={(e) => { importXlsx(e.target.files?.[0]); e.target.value = ""; }} />
          </label>
          <button className="btn" disabled={!defaults} onClick={() => { if (defaults && confirm("Reset all parameters to the defaults?")) setParams(defaults.parameters); }}>Reset to defaults</button>
        </div>
      </div>
      <p className="text-xs text-stone-500">Mode: <b>ai</b> = Claude decides with evidence · <b>code</b> = computed by the app (only Length, Angle of the reel, Product first appears at, Believability) · <b>blank</b> = always left blank. Changes are saved automatically. Import columns: Name, Meaning, Allowed values, Mode.</p>
      {msg && <p className="rounded bg-green-50 p-2 text-sm text-green-900">{msg}</p>}
      {dupes.size > 0 && <p className="rounded bg-red-50 p-2 text-sm text-red-800">Two parameters share a name – rename one: {[...dupes].join(", ")}</p>}
      <div className="divide-y divide-stone-100 rounded-md border border-stone-200">
        {params.map((p, i) => (
          <div key={p.key} className={p.selected ? "" : "bg-stone-50 opacity-70"}>
            <div className="flex items-center gap-2 px-3 py-2">
              <input type="checkbox" checked={p.selected} onChange={(e) => update(i, { selected: e.target.checked })} />
              <button className="flex-1 text-left" onClick={() => setOpen(open === p.key ? null : p.key)}>
                <span className="font-medium">{p.name}</span>
                <span className="ml-2 text-xs text-stone-500">{p.allowed}</span>
              </button>
              <span className={`rounded px-1.5 text-xs ${p.mode === "ai" ? "bg-violet-100 text-violet-800" : p.mode === "code" ? "bg-sky-100 text-sky-800" : "bg-stone-200"}`}>{p.mode}{p.list ? " · list" : ""}</span>
              <button className="btn px-2" onClick={() => move(i, -1)} disabled={i === 0} aria-label="Move up">↑</button>
              <button className="btn px-2" onClick={() => move(i, 1)} disabled={i === params.length - 1} aria-label="Move down">↓</button>
            </div>
            {open === p.key && (
              <div className="grid gap-2 bg-stone-50 px-3 pb-3 sm:grid-cols-2">
                <label className="text-xs">Name<input className="input mt-1" value={p.name} onChange={(e) => update(i, { name: e.target.value })} /></label>
                <label className="text-xs">Mode
                  <select className="input mt-1" value={p.mode} onChange={(e) => update(i, { mode: e.target.value as Mode })}>
                    <option value="ai">ai</option>
                    {CODE_KEYS.includes(p.key) && <option value="code">code</option>}
                    <option value="blank">blank</option>
                  </select>
                </label>
                <label className="text-xs sm:col-span-2">Meaning / definition<textarea className="input mt-1 h-20" value={p.meaning} onChange={(e) => update(i, { meaning: e.target.value })} /></label>
                <label className="text-xs sm:col-span-2">Allowed values (separate with " / ")<input className="input mt-1" value={p.allowed} onChange={(e) => update(i, { allowed: e.target.value })} /></label>
                <label className="flex items-center gap-2 text-xs"><input type="checkbox" checked={p.list} onChange={(e) => update(i, { list: e.target.checked })} /> List parameter (every item gets its own evidence row)</label>
                <div className="text-right"><button className="btn btn-danger" onClick={() => { if (confirm(`Delete "${p.name}"?`)) setParams((ps) => ps.filter((_, j) => j !== i)); }}>Delete</button></div>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
