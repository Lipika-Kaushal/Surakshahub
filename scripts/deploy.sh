#!/usr/bin/env bash
# Deployment entry point used by CI. The hosting target is not decided yet
# (docs/open-questions.md Q4), so this script refuses to pretend it deployed anything.
set -euo pipefail
ENVIRONMENT="${1:?environment required: development|testing|production}"
SHA="${2:?git sha required}"
case "$ENVIRONMENT" in development|testing|production) ;; *) echo "unknown env $ENVIRONMENT"; exit 2;; esac
echo "Requested deploy of $SHA to $ENVIRONMENT"
echo "ERROR: no deployment target configured. Implement this script once the hosting platform"
echo "is approved (ADR required). Images are already published to GHCR by the 'images' job."
exit 1
