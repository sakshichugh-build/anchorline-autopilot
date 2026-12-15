// Cloudflare Worker: on each cron, dispatch the matching GitHub Actions job.
// GitHub Actions is the active trigger in this build; this Worker is the spec's primary option,
// ready to deploy. run_id idempotency makes a duplicate trigger a harmless no-op.

const JOB_BY_CRON = {
  "30 13 * * 2-6": "report",
  "40 14 * * 2-6": "open",
  "0 17 * * 2-6": "midday",
  "30 20 * * 2-6": "exit",
  "45 20 * * 2-6": "exit-backup",
  "30 21 * * 2-6": "mark",
  "30 12 * * 2-6": "linkcheck",
  "15 13 * * 2-6": "inbox",
  "0 * * * *": "inbox",
};

export default {
  async scheduled(event, env, ctx) {
    const job = JOB_BY_CRON[event.cron] || "report";
    const url = `https://api.github.com/repos/${env.GH_OWNER}/${env.GH_REPO}` +
      `/actions/workflows/autopilot.yml/dispatches`;
    await fetch(url, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${env.GH_DISPATCH_TOKEN}`,
        "Accept": "application/vnd.github+json",
        "User-Agent": "anchorline-trigger",
      },
      body: JSON.stringify({ ref: "main", inputs: { job } }),
    });
  },
};
