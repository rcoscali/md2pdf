# Releasing md2pdf

1. Bump `__version__` in `src/md2pdf/cli.py`.
2. Add a `## [X.Y.Z]` section to `CHANGELOG.md`.
3. Tag and push:

   ```sh
   git tag -s vX.Y.Z -m vX.Y.Z && git push origin vX.Y.Z
   ```

The release workflow checks that the tag matches `__version__`, runs the
tests, publishes the single file, the wheel, the sdist, the deb and rpm
packages and `SHA256SUMS`, then starts the `repo` workflow, which rebuilds
the apt and dnf repositories from all releases, signs them with the
repository key (secret `MD2PDF_REPO_SIGNING_KEY`) and deploys them to GitHub
Pages. The same run publishes the screenshots in `images/` at
`/images/screenshots.html`. Rebuild them by hand with
`gh workflow run repo.yml`.
One-time setup: create the secret, then enable Pages with GitHub Actions as
its source (`gh api -X POST repos/OWNER/md2pdf/pages -f build_type=workflow`).
