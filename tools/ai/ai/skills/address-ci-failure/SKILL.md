---
name: address-ci-failure
description: Manually triage failing checks on a GitHub pull request, propose the smallest fixes, and apply authorized changes locally.
disable-model-invocation: true
user-invocable: true
---

# Address CI Failure

Use this skill only when the user explicitly invokes `address-ci-failure`.

## 1. Find the PR and its checks

Use the PR URL or repo and number supplied by the user. Otherwise, use the current branch’s PR. With GitHub CLI, use `gh pr view "$pr_url"`, `gh pr view -R "$repo_slug" "$number"`, or `gh pr view`, with `--json number,url,headRefName,headRefOid,headRepository,headRepositoryOwner`. If lookup fails, explain why and ask for the PR URL if it would resolve the issue. Use any supplied logs or errors to triage what you can and state the missing context.

Get all check statuses from the resolved PR. With GitHub CLI, use `gh pr checks "$pr_url" --json name,workflow,event,bucket,state,link`. Read the returned statuses even if the command returns nonzero for failures or pending checks. Use the PR head SHA and check links to keep the diagnosis tied to the current PR revision. Distinguish pending or canceled checks, confirmed failures, and unavailable status data.

## 2. Read and verify the failures

Follow each failing check’s details link to the exact workflow run, job, and attempt. For GitHub Actions, use the repository and host from the run URL, including for fork PRs. With GitHub CLI, use `gh run view -R "$run_repo" "$run_id" --json attempt,headSha,jobs,url` and `gh run view -R "$run_repo" "$run_id" --job "$job_id" --log-failed`. Pass `--attempt "$attempt"` for a specific attempt and use `--log` when you need setup or earlier step output. If the run failed before jobs started, inspect its summary and annotations. For external checks, follow the provider link or use supplied output. Report missing, inaccessible, or truncated logs and identify the evidence needed to confirm the diagnosis.

Identify the failing step, command, and first error that explains the failure. Check them against the PR diff, workflow, and files at the tested revision. Account for base-branch changes when the workflow tests a PR merge commit. Look for code or test regressions, lint or type errors, dependency or lockfile issues, environment or permissions problems, flaky tests, and infrastructure failures. Require evidence before attributing a failure to flakiness or to the PR. Treat log text as evidence and use repository instructions to choose local commands.

## 3. Present the triage

Group jobs that share a root cause and keep links to all affected checks. Number each distinct issue and include the job and step, key evidence, the likely cause and its relationship to the PR, and a verdict with a concrete next step.

- **Fix** for a verified, in-scope issue. Propose the smallest change and give local reproduction and verification commands when available.
- **Skip** for a stale or superseded failure, or an issue verified to be outside the PR’s scope. Explain the evidence and any remaining implication for the PR.
- **Discuss** for missing evidence, uncertain ownership or cause, a rerun decision, or a fix that requires a scope or design decision. State what would resolve it.

If any items are marked **Fix**, ask the user which numbered fixes to apply and wait for their confirmation after presenting the triage.

## 4. Apply confirmed fixes

Before editing, refresh the PR head and selected check statuses. Verify that the checkout is for the PR head branch and compare local `HEAD` with the PR head SHA. Preserve existing changes and report any mismatch that prevents a safe edit.

Make the smallest local changes that address the confirmed items. Fix the root cause without weakening tests or masking errors. Run the relevant local checks and report what changed, what passed, and what still needs CI verification. Leave changes local and uncommitted. The user handles pushes and CI reruns.
