#!/bin/sh
# Copies an app's legal Markdown into its folder as a page on the legal layout.
# Usage: _tools/app-legal.sh <app id> <privacy|terms> <markdown file>
# The file's "# Title" and "**Last updated …**" lines move into the front matter.
set -e
app=$1 kind=$2 src=$3
heading=$(sed -n '1s/^# //p' "$src")
updated=$(grep -m1 -o '\*\*Last updated [^*]*\*\*' "$src" | sed 's/\*\*Last updated \(.*\)\*\*/\1/')
dir=$(dirname "$0")/..
# The layout adds the app's name to the tab title, so the title leaves it out.
name=$(sed -n 's/^name: *//p' "$dir/_data/apps/$app.yml" | tr -d '"')
title=${heading#"$name "}
{
  printf -- '---\nlayout: legal\napp: %s\ntitle: %s\nheading: %s\nupdated: %s\npermalink: /%s/%s/\n---\n' "$app" "$title" "$heading" "$updated" "$app" "$kind"
  sed -e '1d' -e '/^\*\*Last updated .*\*\*$/d' -e 's/](PRIVACY\.md)/](..\/privacy\/)/g' -e 's/](TERMS\.md)/](..\/terms\/)/g' "$src"
} > "$dir/$app/$kind.md"
