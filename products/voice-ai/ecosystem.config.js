// pm2 process definition for the FastAPI/OpenAI-Realtime backend.
//
// Deliberately a single process, no cluster mode / --workers: the live
// call path keeps per-organization state in-process (the BM25 knowledge
// base cache in app/livekit_agent/memory_kb.py, active Realtime/Sarvam
// sessions), which does not survive being split across multiple workers
// -- a known, accepted limitation, not an oversight (see
// docs/engineering-handbook/TECHNICAL_DEBT.md).
//
// Usage: pm2 start ecosystem.config.js
module.exports = {
  apps: [
    {
      name: "digidara-backend",
      cwd: __dirname,
      script: "venv/bin/uvicorn",
      args: "app.main:app --host 0.0.0.0 --port 8000",
      interpreter: "none",
      autorestart: true,
      max_restarts: 10,
      restart_delay: 3000,
      // Raw stdout/stderr, not JSON -- pm2 timestamps each line itself.
      // This is where [CallStartLatency]/[TurnLatency] and every other
      // print() in the app show up: `pm2 logs digidara-backend`.
      merge_logs: true,
      time: true,
    },
  ],
};
