# GitHub commands

`{o}/{r}` from `gh repo view --json nameWithOwner --jq .nameWithOwner`, or the PR link.

## Fetch

```sh
gh pr view <n> --json number,title,body,author,baseRefName,headRefName,headRefOid,isCrossRepository,maintainerCanModify,url
gh pr diff <n> > $work/change.diff
gh api user --jq .login        # the account the replies go out from
```

The feedback, with thread ids and flags:

```sh
gh api graphql -F owner={o} -F name={r} -F n=<n> -f query='
query($owner: String!, $name: String!, $n: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $n) {
      reviewThreads(first: 100) {
        totalCount
        nodes {
          id isResolved isOutdated path line originalLine
          comments(first: 50) { nodes { databaseId author { login } body url } }
        }
      }
      reviews(first: 100) { totalCount nodes { databaseId author { login } state body url } }
      comments(first: 100) { totalCount nodes { databaseId author { login } body url } }
    }
  }
}'
```

A thread's first comment is the item; the rest is its discussion, read in full. A `totalCount` above 100 means the list was capped: say so.

**GraphQL blocked:** REST gives the same items without `isResolved`/`isOutdated` or thread ids; treat every inline thread as open, say so, and skip resolving.

```sh
gh api --paginate repos/{o}/{r}/pulls/<n>/comments    # inline: id, in_reply_to_id, path, line, body, user
gh api --paginate repos/{o}/{r}/pulls/<n>/reviews
gh api --paginate repos/{o}/{r}/issues/<n>/comments
```

## Reply and resolve

Write each body to a file first, so quotes and backticks survive.

```sh
# a reply on a thread: <id> is the databaseId of the thread's first comment
gh api repos/{o}/{r}/pulls/<n>/comments/<id>/replies -F body=@$work/reply-<k>.md --jq .html_url

# resolve a thread: <thread> is the thread's GraphQL id
gh api graphql -F id=<thread> -f query='
mutation($id: ID!) { resolveReviewThread(input: {threadId: $id}) { thread { isResolved } } }'

# the one PR comment for review summaries and PR comments
gh api repos/{o}/{r}/issues/<n>/comments -F body=@$work/summary.md --jq .html_url
```

Confirm each write returned a link or `isResolved: true`; a failed write is listed in the recap, never retried silently.
