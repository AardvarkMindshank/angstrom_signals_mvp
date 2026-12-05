#!/usr/bin/env bash
# Records the training videos named in QUEUE (or video/training/queue.txt) on the new app, signed in as the demo
# account, into out/video/<name>/ (voice, frames, cards, final video.mp4). One video failing does not stop the others.
set -uo pipefail
failed=""
list="${QUEUE:-$(grep -v '^#' video/training/queue.txt | grep -v '^\s*$')}"
for slug in $list; do
  dir="out/video/$slug"
  mkdir -p "$dir/voice"
  ln -sfn "$(pwd)/out/video/voice_model" "$dir/voice_model"
  export SCRIPT="video/training/$slug.json"
  echo "::group::$slug"
  if python video/narrate.py "$dir" \
     && node video/app_record.js "$dir" \
     && CARD_SCALE=1.5 python video/cards.py "$dir" \
     && python video/app_build.py "$dir"; then
    echo "$slug: done"
  else
    echo "::warning::$slug failed"; failed="$failed $slug"
  fi
  # Keep the video, its captions and chapters, and the step pictures for checking; drop the working files.
  rm -rf "$dir/frames" "$dir/voice" "$dir/voice_model" "$dir/main.mp4" "$dir/intro.mp4" "$dir/outro.mp4"
  echo "::endgroup::"
done
echo "Failed:${failed:- none}" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
