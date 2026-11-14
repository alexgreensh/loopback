#!/usr/bin/env bash
# sync-plugin-folder.sh
#
# Regenerates plugins/loopback/, the self-contained plugin folder, from the canonical skill at skills/loopback/,
# the scorer agent, the Claude and Codex manifests, LICENSE, NOTICE and scripts/plugin-README.md.
# Codex installs it from .agents/plugins/marketplace.json and Grok Build from .grok-plugin/marketplace.json.
#
# WHY a real copy: Codex resolves marketplace plugins only from a subdirectory (./plugins/<name>) and its install
# copy does not follow symlinks, so the nested folder must hold real files.
# WHY git ls-files: only tracked (or staged) files are copied, so work folders and scratch never reach the plugin.
#
# Run before every release. Idempotent: an in-sync tree gives no git diff. --check fails if the folder is stale.
set -euo pipefail
[ -n "${BASH_VERSION:-}" ] || { echo "ERROR: run with bash" >&2; exit 2; }
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
for m in .agents/plugins/marketplace.json .codex-plugin/plugin.json .claude-plugin/plugin.json scripts/plugin-README.md \
         LICENSE NOTICE assets/icon.png skills/loopback/SKILL.md agents/loopback-scorer.md; do
  [ -e "${ROOT}/${m}" ] || { echo "ERROR: missing ${m} (is ROOT right? ${ROOT})" >&2; exit 3; }
done
NESTED="${ROOT}/plugins/loopback"; mkdir -p "${ROOT}/plugins"
STAGE="$(mktemp -d "${ROOT}/plugins/.stage-XXXXXX")"; trap 'rm -rf "${STAGE}"' EXIT
mkdir -p "${STAGE}/.codex-plugin" "${STAGE}/.claude-plugin" "${STAGE}/assets"
cp "${ROOT}/.codex-plugin/plugin.json" "${STAGE}/.codex-plugin/"
cp "${ROOT}/.claude-plugin/plugin.json" "${STAGE}/.claude-plugin/"
cp "${ROOT}/scripts/plugin-README.md" "${STAGE}/README.md"
cp "${ROOT}/LICENSE" "${ROOT}/NOTICE" "${STAGE}/"
cp "${ROOT}/assets/icon.png" "${STAGE}/assets/"
cd "${ROOT}"; count=0
while IFS= read -r f; do mkdir -p "${STAGE}/$(dirname "$f")"; cp -p "$f" "${STAGE}/$f"; count=$((count + 1)); done \
  < <(git ls-files skills/ agents/ | grep -v -E '__pycache__|\.pyc$')
[ "${count}" -ge 10 ] || { echo "ERROR: only ${count} skill files copied; is the skill committed or staged?" >&2; exit 4; }
v1="$(grep -o '"version": *"[^"]*"' .codex-plugin/plugin.json)"; v2="$(grep -o '"version": *"[^"]*"' .claude-plugin/plugin.json)"
[ "${v1}" = "${v2}" ] || { echo "ERROR: Codex (${v1}) and Claude (${v2}) manifests disagree on the version" >&2; exit 5; }
if [ "${1:-}" = "--check" ]; then
  diff -r "${STAGE}" "${NESTED}" >/dev/null 2>&1 || { echo "STALE: plugins/loopback differs from the skill. Run scripts/sync-plugin-folder.sh" >&2; exit 1; }
  echo "plugins/loopback is in sync"; exit 0
fi
rm -rf "${NESTED}"; mv "${STAGE}" "${NESTED}"; trap - EXIT
echo "Synced plugins/loopback (${count} skill and agent files, ${v1})"
