import { useState } from "react";
import { Zap } from "lucide-react";
import { useAuth } from "../auth";
import { errorMessage } from "../api/client";

export default function LoginPage() {
  const { setupRequired, signIn } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await signIn(username.trim(), password);
    } catch (err) {
      setError(errorMessage(err, "Sign-in failed"));
    } finally {
      setBusy(false);
    }
  }

  const input = "w-full px-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500";

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm bg-white rounded-xl border border-slate-200 p-7 space-y-4 shadow-sm">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 bg-blue-600 rounded-lg flex items-center justify-center">
            <Zap className="w-5 h-5 text-white" />
          </div>
          <span className="text-xl font-bold text-slate-900 tracking-tight">AutoLogik</span>
        </div>
        <div>
          <h1 className="font-semibold text-slate-900">{setupRequired ? "Create the admin account" : "Sign in"}</h1>
          {setupRequired && <p className="text-xs text-slate-500 mt-1">First launch: this account will manage the platform.</p>}
        </div>
        <input value={username} onChange={(e) => setUsername(e.target.value)} placeholder="Username" autoComplete="username" required minLength={3} className={input} />
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Password (8+ characters)" autoComplete={setupRequired ? "new-password" : "current-password"} required minLength={8} className={input} />
        {error && <p className="text-sm text-red-600 whitespace-pre-line">{error}</p>}
        <button disabled={busy} className="w-full py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 disabled:opacity-50">
          {busy ? "…" : setupRequired ? "Create account" : "Sign in"}
        </button>
      </form>
    </div>
  );
}
