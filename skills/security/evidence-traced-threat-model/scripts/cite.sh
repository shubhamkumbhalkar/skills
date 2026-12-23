#!/bin/bash
# Print the lines a citation points at, read from a pinned commit (not the working tree).
# usage: cite.sh REPO_DIR SHA path/to/file:START-END
set -eu
repo=$1; sha=$2; spec=$3
path=${spec%%:*}; range=${spec#*:}; a=${range%-*}; b=${range#*-}
echo "== $path:$a-$b @ ${sha:0:7}"
git -C "$repo" show "$sha:$path" | awk -v a="$a" -v b="$b" 'NR>=a && NR<=b {printf "%4d  %s\n", NR, $0}'
