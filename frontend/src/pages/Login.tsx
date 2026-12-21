import { useState } from "react";
import { api, setPassword } from "../api";

export default function Login({ onDone }: { onDone: () => void }) {
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await api.login(pw);
      setPassword(pw);
      onDone();
    } catch (x) {
      setErr((x as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={submit} className="card w-full max-w-sm space-y-3">
        <h1 className="text-lg font-bold text-green-900">🎬 Insta Reel Analyser</h1>
        <label className="block text-sm">App password
          <input type="password" className="input mt-1" value={pw} onChange={(e) => setPw(e.target.value)} autoFocus />
        </label>
        {err && <p className="text-sm text-red-700">{err}</p>}
        <button className="btn btn-primary w-full justify-center" disabled={!pw || busy}>{busy ? "Checking…" : "Log in"}</button>
      </form>
    </div>
  );
}
