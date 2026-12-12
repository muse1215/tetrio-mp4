// tetrio-mp4 server-convert intake proxy (Cloudflare Worker, prototype, not deployed)
// Secrets: GITHUB_TOKEN (fine-grained, actions:write on conversion repo), TURNSTILE_SECRET
// Vars: GH_REPO="owner/repo", MAX_BYTES="5242880"
const hits = new Map();
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method !== "POST" || url.pathname !== "/convert")
      return new Response("POST /convert {replay_url, turnstile_token}", { status: 404 });
    const ip = req.headers.get("cf-connecting-ip") || "?";
    const now = Date.now();
    const recent = (hits.get(ip) || []).filter(t => now - t < 3600e3);
    if (recent.length >= 5) return new Response("rate limited", { status: 429 });
    const body = await req.json().catch(() => null);
    if (!body?.replay_url || !/^https:\/\//.test(body.replay_url))
      return new Response("replay_url (https) required", { status: 400 });
    if (env.TURNSTILE_SECRET) {
      const v = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ secret: env.TURNSTILE_SECRET, response: body.turnstile_token, remoteip: ip }),
      }).then(r => r.json()).catch(() => null);
      if (!v?.success) return new Response("turnstile failed", { status: 403 });
    }
    const jobId = crypto.randomUUID();
    const r = await fetch(`https://api.github.com/repos/${env.GH_REPO}/dispatches`, {
      method: "POST",
      headers: { authorization: `Bearer ${env.GITHUB_TOKEN}`, accept: "application/vnd.github+json", "user-agent": "tetrio-mp4-proxy" },
      body: JSON.stringify({ event_type: "convert", client_payload: { job_id: jobId, replay_url: body.replay_url, options: String(body.options || "").slice(0, 200) } }),
    });
    if (!r.ok) return new Response("dispatch failed", { status: 502 });
    recent.push(now); hits.set(ip, recent);
    return Response.json({ job_id: jobId, status: "queued" });
  },
};
