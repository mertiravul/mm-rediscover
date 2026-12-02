#!/bin/bash
# Snapshots of set.mm for history/ (H1 and savask), plus savask's candidate list.
# Each snapshot is set.mm at a fixed commit of github.com/metamath/set.mm (branch develop);
# the git blob hash is checked after download.
set -e
cd "$(dirname "$0")"
mkdir -p data/history data/savask
get() {  # name commit blob-hash
  f=data/history/set_$1.mm
  if [ ! -f "$f" ]; then
    curl -L -s -o "$f" "https://raw.githubusercontent.com/metamath/set.mm/$2/set.mm"
  fi
  [ "$(git hash-object "$f")" = "$3" ] || { echo "hash mismatch: $f"; exit 1; }
  echo "ok $f"
}
get 2016    d3c116ab7db67993e022b3007b3f3ef508ec296d c631c48968d860e68cdac60adc9bb9728b194148  # last commit of 2016
get 2022jul fc5be4b5ee1c77ca48aa056e6de8f9b0d2b70716 b55d5fe566cf60d1b869f6b8144d0f17288b6dfb  # 2022-07-04, the day before savask's post
get 2022    7a4a1886b2a661013ba432e0b513aa1964a1608a 23826ce50ed4a1b5c425fea5561be794c08bc7cb  # last commit of 2022
get 2024    f9d5a5229a02952910ce0a13e5e53906e671669b c2a005a6ff9b7b2976db195c47ffca9d76437ada  # last commit of 2024
f=data/savask/lemmata.txt
[ -f "$f" ] || curl -L -s -o "$f" https://gist.githubusercontent.com/savask/13649ae9f1114544dd3d79f3ba01622f/raw/fe1e99caa1396e63813b839e014ef04ec76abab1/lemmata_suggestions
echo "ok $f ($(wc -l < $f | tr -d ' ') candidates)"
