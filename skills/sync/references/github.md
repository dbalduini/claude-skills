# GitHub and git commands

`{o}/{r}` from `gh repo view --json nameWithOwner --jq .nameWithOwner`. Write outputs to `<work>/` and read them with `rg`/`jq`, not whole.

## The range

```sh
rg -o 'dtb: based on [0-9a-f]+' .dtb/                # start point
git log -1 --format=%H -- .dtb/                     # fallback start point
git log -1 --format=%cI <start>                     # its date, for the PR search
git log --oneline <start>..HEAD
git diff --name-status --find-renames <start> HEAD
```

## Merged PRs

```sh
gh pr list --state merged --base <main> --search "merged:>=<date>" --limit 100 \
  --json number,title,body,author,mergedAt,mergeCommit,url > <work>/prs.json
```

Keep only the PRs whose merge commit is in the range: `git merge-base --is-ancestor <mergeCommit> HEAD` and not `git merge-base --is-ancestor <mergeCommit> <start>`. 100 results means the list was capped: narrow the dates and say so.

**Fix PRs:** title type `fix`, `revert`, `hotfix`. The PR that introduced the bug:

```sh
git blame -L <a>,<b> <fix commit>^ -- <file>       # who last touched the lines the fix changed
gh pr list --state merged --search "<commit sha>" --json number,url
```

## Review feedback of a PR

REST, paginated; enough for `sync`, which reads and never resolves:

```sh
gh api --paginate repos/{o}/{r}/pulls/<n>/comments  > <work>/pr-<n>-inline.json   # path, line, body, user, in_reply_to_id
gh api --paginate repos/{o}/{r}/pulls/<n>/reviews   > <work>/pr-<n>-reviews.json
gh api --paginate repos/{o}/{r}/issues/<n>/comments > <work>/pr-<n>-comments.json
```

Leave out bare status bots (deploy previews, coverage, CI summaries); review bots and linters stay in. A thread's replies are part of the evidence: a `**WON'T**` that the reviewer accepted settles a rule as much as a `**DO**`.
