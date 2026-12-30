#!/usr/bin/env sh
set -eu

PLUGIN_DIR="${HOME}/.gemini/config/plugins/tiktok-lens"
SKILL_DIR="${HOME}/.gemini/skills/tiktok-lens"
REPO_URL="https://github.com/qah33-rgb/tiktok-lens-plugin.git"

mkdir -p "$(dirname "$PLUGIN_DIR")" "$(dirname "$SKILL_DIR")"

if [ -d "$PLUGIN_DIR/.git" ]; then
  git -C "$PLUGIN_DIR" pull --ff-only
else
  rm -rf "$PLUGIN_DIR"
  git clone --depth=1 "$REPO_URL" "$PLUGIN_DIR"
fi

rm -rf "$SKILL_DIR"
cp -R "$PLUGIN_DIR/skills/tiktok-lens" "$SKILL_DIR"

echo "Installed tiktok-lens plugin to $PLUGIN_DIR and skill to $SKILL_DIR"
