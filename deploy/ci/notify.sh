#!/usr/bin/env bash
# The pipeline's Telegram message (from @PiFleetAlertsBot, with the bot files PiFleet's install_runner.sh puts on
# the runner). Reads STATUS (job.status), TESTS and DEPLOY (step outcomes), TARGET and GitHub's own variables.
# Never fails the job: a missed message is not a failed deploy.
set -uo pipefail
dir=${TELEGRAM_DIR:-/etc/ghrunner}
if ! token=$(cat "$dir/telegram_bot_token" 2>/dev/null) || ! chat=$(cat "$dir/telegram_chat_id" 2>/dev/null); then
  echo "no Telegram bot files in $dir; not sending"
  exit 0
fi
sha=${GITHUB_SHA:-$(git rev-parse HEAD)}
subject=$(git log -1 --format=%s "$sha" 2>/dev/null)
if [[ $subject =~ ^Merge\ pull\ request\ (#[0-9]+) ]]; then  # a PR merged in the app: its title is the body's first line
  title=$(git log -1 --format=%b "$sha" | head -n 1)
  [ -z "$title" ] || subject="$title (${BASH_REMATCH[1]})"
fi
commit="${sha:0:7} $subject"
run=${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY:-filtercoffeeway/talkbetter}/actions/runs/${GITHUB_RUN_ID:-}
case ${STATUS:-}:${TESTS:-}:${DEPLOY:-} in
  success:*) text="✅ TalkBetter deployed to ${TARGET:-echo}: $commit" ;;
  *:failure:*) text="❌ TalkBetter tests failed, nothing deployed: $commit
$run" ;;
  *:*:failure) text="❌ TalkBetter deploy to ${TARGET:-echo} failed: $commit
Log: $run
To roll back, revert the commit on main." ;;
  *) text="⚪ TalkBetter deploy ${STATUS:-ended}: $commit
$run" ;;
esac
# The token goes to curl on stdin, not the command line.
printf 'url = "https://api.telegram.org/bot%s/sendMessage"\n' "$token" |
  curl -fsS -o /dev/null --max-time 20 -K - --data-urlencode "chat_id=$chat" --data-urlencode "text=$text" ||
  echo "Telegram send failed"
exit 0
