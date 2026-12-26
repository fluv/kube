# DeepSeek reviews

Edit [the receiver](https://github.com/fluv/.github/tree/main/deepseek/server)
and update the image digest here. A restart alone retains the pinned build.

Before deployment, provision `claude/deepseek-reviewer-app` outside Git.
Use the GitHub App’s `app-id`, PEM `private-key` and matching `webhook-secret`.
Omit the installation ID. It is available at token exchange.

If reviews are missing, check `deepseek/api-key` even when the pod is ready.
Request a review from `fluv-deepseek[bot]` and verify a formal review on the
current commit. For delivery failures, use the App’s **Recent Deliveries**.
