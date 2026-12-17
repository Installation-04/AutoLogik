#!/usr/bin/env bash
# Fusionne la PR, crée le tag et publie la release avec AutoLogik.exe.
# À lancer depuis ton poste, avec `gh` connecté (gh auth login).
# Usage : scripts/release.sh [version] [numéro_de_PR]   ex. scripts/release.sh v3.0.0 1
set -euo pipefail

VERSION="${1:-v3.0.0}"
PR="${2:-1}"
REPO="${REPO:-Installation-04/AutoLogik}"

[[ "$VERSION" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "Version invalide : $VERSION (attendu vX.Y.Z)"; exit 1; }
command -v gh >/dev/null || { echo "gh (GitHub CLI) est requis"; exit 1; }

echo "→ Vérification des contrôles de la PR #$PR"
gh pr checks "$PR" --repo "$REPO" || { echo "Des contrôles échouent ou sont en cours : abandon."; exit 1; }

read -r -p "Fusionner la PR #$PR (squash) et publier $VERSION ? [o/N] " ok
[[ "$ok" =~ ^[oOyY]$ ]] || { echo "Annulé."; exit 0; }

echo "→ PR prête pour revue + fusion"
gh pr ready "$PR" --repo "$REPO" || true
gh pr merge "$PR" --repo "$REPO" --squash --delete-branch

echo "→ Création du tag $VERSION sur la branche par défaut"
BASE=$(gh repo view "$REPO" --json defaultBranchRef --jq .defaultBranchRef.name)
SHA=$(gh api "repos/$REPO/commits/$BASE" --jq .sha)
gh release create "$VERSION" --repo "$REPO" --target "$SHA" --title "$VERSION" --generate-notes

echo "→ Attente du build Windows (déclenché par le tag)"
sleep 15
RUN=$(gh run list --repo "$REPO" --workflow build-windows.yml --event push --limit 1 --json databaseId --jq '.[0].databaseId')
gh run watch "$RUN" --repo "$REPO" --exit-status

echo "✔ Release publiée : https://github.com/$REPO/releases/tag/$VERSION"
