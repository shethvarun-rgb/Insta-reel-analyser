import { useEffect, useState } from "react";
import { api } from "../api";
import type { Ctx } from "../App";
import type { BackendStatus } from "../types";

const yes = (b: boolean) => (b ? <span className="text-green-800">✔ yes</span> : <span className="text-red-700">✘ no</span>);

export default function SettingsPage({ ctx }: { ctx: Ctx }) {
  const { settings, setSettings, defaults } = ctx;
  const [st, setSt] = useState<BackendStatus | null>(null);
  const [err, setErr] = useState("");
  const check = () => { setErr(""); setSt(null); api.status().then(setSt).catch((e) => setErr(e.message)); };
  useEffect(check, []);
  const num = (k: "believability_many" | "believability_some" | "min_comments", v: string) =>
    setSettings((s) => ({ ...s, [k]: Math.max(0, parseInt(v || "0", 10)) }));
  const list = (k: "known_products" | "skincare_brands", v: string) =>
    setSettings((s) => ({ ...s, [k]: v.split(/\r?\n/).map((x) => x.trim()).filter(Boolean) }));

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <div className="card space-y-3">
        <h2 className="font-semibold">Thresholds</h2>
        <label className="block text-sm">Believability – "Many collabs" from this many skincare/beauty collab posts (last 30 posts)
          <input type="number" className="input mt-1 w-32" value={settings.believability_many} onChange={(e) => num("believability_many", e.target.value)} /></label>
        <label className="block text-sm">Believability – "Some collabs" from
          <input type="number" className="input mt-1 w-32" value={settings.believability_some} onChange={(e) => num("believability_some", e.target.value)} /></label>
        <label className="block text-sm">Comments – minimum fetched comments needed to judge
          <input type="number" className="input mt-1 w-32" value={settings.min_comments} onChange={(e) => num("min_comments", e.target.value)} /></label>
        {settings.believability_some > settings.believability_many && <p className="text-sm text-red-700">"Some" must not be higher than "Many".</p>}
        <button className="btn" disabled={!defaults} onClick={() => defaults && confirm("Reset all settings to defaults?") && setSettings(defaults.settings)}>Reset settings to defaults</button>
      </div>
      <div className="card space-y-3">
        <div className="flex items-center"><h2 className="font-semibold">Backend health</h2><button className="btn ml-auto" onClick={check}>Check again</button></div>
        {err && <p className="text-sm text-red-700">{err}</p>}
        {!st && !err && <p className="text-sm text-stone-500">Checking…</p>}
        {st && (
          <table className="w-full text-sm"><tbody>
            <tr><td className="td">Claude API key present</td><td className="td">{yes(st.api_key)}</td></tr>
            <tr><td className="td">Instagram cookies present</td><td className="td">{yes(st.cookies)}</td></tr>
            <tr><td className="td">ffmpeg installed</td><td className="td">{yes(st.ffmpeg)}</td></tr>
            <tr><td className="td">Speech-to-text model</td><td className="td">{st.whisper_model} ({st.whisper_loaded ? "loaded" : "loads on first reel"})</td></tr>
            <tr><td className="td">Claude model</td><td className="td">{st.claude_model}</td></tr>
            <tr><td className="td">Temp folder empty</td><td className="td">{yes(st.temp_empty)}</td></tr>
            {st.mock && <tr><td className="td text-red-700" colSpan={2}>MOCK_CLAUDE is on – Claude is not being called (testing only).</td></tr>}
          </tbody></table>
        )}
        <p className="text-xs text-stone-500">Keys and cookies are set as Hugging Face Space secrets and are never sent to this page.</p>
      </div>
      <div className="card space-y-2">
        <h2 className="font-semibold">Known products</h2>
        <p className="text-xs text-stone-500">One per line. Used for the "Product" parameter.</p>
        <textarea className="input h-48" defaultValue={settings.known_products.join("\n")} key={"kp" + settings.known_products.length}
          onBlur={(e) => list("known_products", e.target.value)} />
      </div>
      <div className="card space-y-2">
        <h2 className="font-semibold">Skincare / beauty brand words</h2>
        <p className="text-xs text-stone-500">One per line. A post counts as a skincare/beauty collab when a tagged or mentioned account (or the caption of a paid post) contains one of these.</p>
        <textarea className="input h-48" defaultValue={settings.skincare_brands.join("\n")} key={"sb" + settings.skincare_brands.length}
          onBlur={(e) => list("skincare_brands", e.target.value)} />
      </div>
    </div>
  );
}
