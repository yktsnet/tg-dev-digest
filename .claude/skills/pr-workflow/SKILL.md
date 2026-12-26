---
name: pr-workflow
description: Standard flow from implementing an Issue file to a local commit. Does not push or create a PR (issue-finish does that)
disable-model-invocation: true
---
Execute the issue with the steps below. Pass the issue file path in $ARGUMENTS.
**Premise: the AI is responsible only up to writing the code and committing locally. The user and issue-finish do push, PR creation, merge and runtime verification. Never touch the remote (origin / GitHub) at all.**

1. Read the issue file
2. With `git status`, confirm the branch is `claude/{id}-{branch-slug}` and the working tree is clean (issue() has already created the branch and worktree). If not, report and stop
3. Read the target files and implement
4. Do the pre-submission checks per the issue's 「確認」 items and the repo CLAUDE.md's 「静的チェック / 検証手段」. Also read the code to confirm caller and import consistency. Do not run execution or deployment commands (rebuild / deploy / production start)
5. If the issue's 保証 section affects what the repo's guarantee ledger `docs/guarantees/` states (new, changed or retired guarantee), add, fix or delete rows in the table of the relevant file, in the same PR as the tests, following 「運用」 in `docs/guarantees/README.md`. Treat a missed ledger update as incomplete implementation
6. Run `git add {changed files}` and confirm that `git diff --name-only --cached` matches the issue's 「対象」 field exactly (if you updated the guarantee ledger, it must be included in 「対象」 too). If they differ, return to implementation
7. Commit (include a guarantee ledger update in the same commit). Put the report in the message body (issue-finish uses this body as the PR body as is). Create no temporary files; pass it on stdin with a heredoc so it fits in one command:
   ```
   git commit -F - <<'EOF'
   {type}: {タイトル}

   ## 変更内容
   {issueの内容フィールドを展開}

   ## 保証
   {issueの保証節の各項目 → それを固定したテスト（ファイル・テスト名）の対応。テストを伴わない場合は Issue と同じく `なし（理由）` }

   ## 静的確認結果
   {確認項目に対する結果。git diff --name-only --cached の出力を含める}

   ## 検証手順
   {Agent側で完結しない確認（実行・デプロイ・目視）を、リポ CLAUDE.md の検証手順の雛形に従って記載。なければ省略}
   EOF
   ```
8. Get a review with `crit`. Start `crit --base-branch main` with `run_in_background: true` and pass on the printed URL (`http://localhost:<port>`) as is, with 「ブラウザでレビューし、終わったら Finish Review を押してください」. Block until the user presses Finish Review; **do not read the review file beforehand or ask the user to type anything**. When it completes, address the comments following the instructions on stdout, adding commits if needed. With no comments, go straight on (one round only; do not open crit again after addressing them)
9. Finish without pushing or creating a PR. Output the following:
   ✅ Committed on {branch}: {type}: {タイトル}
   Review: git diff main...{branch}
   Next: issue-finish → push・PR作成・マージ
