// GitHub Actions schedule runs hours late under load, so a Cloudflare Cron Trigger calls
// workflow_dispatch to start on time. A dispatch starts running within seconds.
export default {
  async scheduled(_controller, env) {
    await dispatch(env, fetch);
  },
};

export async function dispatch(env, fetchImpl) {
  const url = `https://api.github.com/repos/${env.REPO}/actions/workflows/${env.WORKFLOW}/dispatches`;
  const res = await fetchImpl(url, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      // The GitHub API rejects requests without a User-Agent
      "User-Agent": "tg-dev-digest-trigger",
    },
    body: JSON.stringify({ ref: env.REF || "main" }),
  });
  if (res.status !== 204) {
    // Throwing records the failure in the Workers logs and the Cron run history
    throw new Error(`dispatch failed: ${res.status} ${await res.text()}`);
  }
}
