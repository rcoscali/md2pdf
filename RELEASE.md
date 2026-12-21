# Releasing md2pdf

1. Bump `__version__` in `src/md2pdf/cli.py`.
2. Add a `## [X.Y.Z]` section to `CHANGELOG.md`.
3. Tag and push:

   ```sh
   git tag -s vX.Y.Z -m vX.Y.Z && git push origin vX.Y.Z
   ```

The release workflow checks that the tag matches `__version__`, runs the
tests, publishes the single file, the wheel, the sdist, the deb and rpm
packages, the Windows zip and MSI (`md2pdf-X.Y.Z-windows-x64.zip` and
`.msi`), `md2pdf-codesign.cer` when the repository has it and SignPath does
not sign the MSI, the CycloneDX SBOM `md2pdf-X.Y.Z-sbom.cdx.json`
(`packaging/sbom.py`, derived from `packaging/windows/components.json`), and
`SHA256SUMS`
(which lists every asset except `md2pdf-codesign.cer`), then starts the `repo` workflow, which rebuilds
the apt and dnf repositories from all releases, signs them with the
repository key (secret `MD2PDF_REPO_SIGNING_KEY`) and deploys them to GitHub
Pages. The same run publishes the screenshots in `images/` at
`/images/screenshots.html`, and the manual as `/md2pdf-manual.pdf`: it builds
it from `docs/manual/` with `build-manual.py`, then `build-repo.sh` copies the
file into the site and adds its link to `/index.html`. Rebuild the site by hand
with `gh workflow run repo.yml`.
The last chapter of that manual is its history, read from git: the tag pushed
at step 3 is what files the amendments since the previous release under
`X.Y.Z`. Tag a commit of `main` itself, pushed before the tag: a tag on a
commit that `main` only reaches through a merge commit contains none of the
amendments the merge brought, and they stay `Unreleased`. A site rebuilt
before the tag exists lists them as `Unreleased` too; the build fails when the
chapter names no release at all, the sign of a clone without its tags.
One-time setup: create the secret, then enable Pages with GitHub Actions as
its source (`gh api -X POST repos/OWNER/md2pdf/pages -f build_type=workflow`).

## The Windows packages at each release

The `release` workflow has three jobs for Windows, in this order. Nothing is
done by hand at a release; this is what to read when one of them fails.

1. `windows` (on `windows-latest`) checks that the tag matches `__version__`,
   restores the cache of downloads, builds the zip and the MSI with
   `packaging/windows/build.ps1`, signs the MSI if signing is configured (see
   below), runs `packaging/windows/smoke-test.ps1` on the signed MSI, so that
   the published file is the tested file, and uploads the zip, the MSI and
   `md2pdf-codesign.cer` (if the repository has it and SignPath is not the
   signer) as the artifact
   `windows-packages`. The upgrade test starts from the MSI of the latest
   release when that is of an older version; otherwise the smoke test
   rebuilds the MSI with a higher patch number.
2. `release`, which needs `windows`, downloads that artifact into `dist`,
   lists the zip and the MSI in `SHA256SUMS`, and publishes everything. A
   failure of the `windows` job therefore blocks the whole release: nothing is
   published.
3. `winget` runs after `release`, only when the secret `WINGET_TOKEN` exists.
   It downloads `wingetcreate.exe` 1.28.1.0 from its GitHub release, stops
   unless its SHA-256 equals the one pinned in the job, and runs
   `wingetcreate update rcoscali.md2pdf`
   with the new version and the address of the MSI of the release, which
   opens a pull request on `microsoft/winget-pkgs`. A failure of this job,
   for instance because a pull request for that version is already open,
   does not fail the release, which is already published.

To redo the WinGet update by hand, on a Windows workstation, with the
maintainer's token (see the next section) and the version `X.Y.Z` of an
existing release:

```powershell
$env:WINGET_CREATE_GITHUB_TOKEN = "<the token>"
.\wingetcreate.exe update rcoscali.md2pdf --version X.Y.Z `
  --urls https://github.com/rcoscali/md2pdf/releases/download/vX.Y.Z/md2pdf-X.Y.Z-windows-x64.msi `
  --submit
```

`wingetcreate.exe` is the one the job uses, downloaded from
<https://github.com/microsoft/winget-create/releases/download/v1.28.1.0/wingetcreate.exe>
and run from the folder that holds it. Check it first:
`(Get-FileHash .\wingetcreate.exe -Algorithm SHA256).Hash` must be
`63D980BA79E97042395BD6EB5992C2DB9E01E9E7A8A22958A95C288F27310413`. To read
the manifest files before anything is submitted, replace `--submit` by
`--out <directory>`, which writes them there.

The job runs `wingetcreate.exe` with the token, which can write to all your
public repositories, so the version is pinned. To move to a newer one, take
the `wingetcreate.exe` asset of a release of
<https://github.com/microsoft/winget-create/releases>, download it, compute
its SHA-256 and compare it with the file `wingetcreate.exe.txt` published
beside it, then change `$wingetcreateUrl` and `$wingetcreateSha256` in the
`winget` job of `.github/workflows/release.yml`, and the version, address and
SHA-256 in this file.

## One-time setup: WinGet

`wingetcreate update` can only update a package that already exists in
`microsoft/winget-pkgs`. The first version is submitted by hand, after the
first release that carries the MSI has been published. Until Microsoft has
accepted that submission, `winget install rcoscali.md2pdf` does not work, and
the README says so.

1. On a Windows workstation, download `wingetcreate.exe` 1.28.1.0, the
   version the `winget` job uses, from the address given above, check its
   SHA-256 as shown there, and run `.\wingetcreate.exe new <MSI URL>` from its
   folder, on the address of the MSI of that release:

   ```powershell
   .\wingetcreate.exe new https://github.com/rcoscali/md2pdf/releases/download/vX.Y.Z/md2pdf-X.Y.Z-windows-x64.msi
   ```

   `wingetcreate new` downloads the MSI, computes its SHA-256, reads what the MSI says about
   itself, and asks for the rest. The answers:

   | Question | Answer |
   |---|---|
   | Package identifier | `rcoscali.md2pdf` |
   | Publisher | `Rémi Cohen-Scali` |
   | Package name | `md2pdf` |
   | License | `MIT` |
   | License URL | `https://github.com/rcoscali/md2pdf/blob/main/LICENSE` |
   | Package URL / publisher URL | `https://github.com/rcoscali/md2pdf` |
   | Short description | `Markdown to PDF with diagrams, math and a linked table of contents` |
   | Locale | `en-US` |

   For the installer, keep the architecture `x64` and the scope `user`: the
   MSI installs for the current user unless told otherwise, and `winget
   install` must not need administrator rights. If `wingetcreate` offers two
   installers for the one MSI (user and machine), keep the user one only.

   `packaging/winget/make-manifests.py` writes the same three manifests
   without Windows or `wingetcreate`, taking the code, the version, the
   publisher and the SHA-256 from the MSI itself:

   ```sh
   packaging/winget/make-manifests.py md2pdf-X.Y.Z-windows-x64.msi packaging/winget/manifests
   ```

   That is what the committed `packaging/winget/manifests/` holds, and what
   `tests/test_winget.py` keeps from drifting away from the generator. Use it
   when you want to read the manifests in a pull request before they reach
   `microsoft/winget-pkgs`, or to check an MSI you have not signed yet. It
   needs `msitools` on Linux (`apt-get install msitools`); on Windows it uses
   Windows Installer through `msi.dll`. `.github/workflows/winget-validate.yml`
   runs it from the release's MSI and then `winget validate --manifest` and
   `winget install --manifest` on a Windows runner, which is what proves the
   manifests install before they are submitted.

2. When it offers to submit, authenticate to GitHub as you are asked (or set
   `WINGET_CREATE_GITHUB_TOKEN` first, as below) and let it open the pull
   request on `microsoft/winget-pkgs`. Microsoft's validation runs on that
   pull request; answer what its reviewers ask. The package becomes
   installable once the pull request is merged.

3. Create the token the `winget` job uses. In GitHub, Settings, Developer
   settings, Personal access tokens, Tokens (classic), generate a token with
   the single scope `public_repo` (`wingetcreate` does not support
   fine-grained tokens). Store it as the secret `WINGET_TOKEN`; the command
   asks for the value:

   ```sh
   gh secret set WINGET_TOKEN --repo rcoscali/md2pdf
   ```

   The next release then submits its version by itself.

## One-time setup: signing with your own certificate

Without a signing secret the release publishes the MSI unsigned, and says so
in the log of the `windows` job. To sign it with a certificate of your own,
create a self-signed code-signing certificate and store it in the repository's
secrets. Do this on a trusted workstation; the private key never goes into
the repository.

1. Create the key and the certificate (RSA 4096, SHA-256, valid three years,
   usable for code signing only). The key stays in a private directory
   outside the repository. `openssl` asks for a passphrase to protect the
   key. The commands of this section are for Linux (they use GNU `base64`);
   the maintainer runs them in WSL:

   ```sh
   install -d -m 700 ~/.local/share/md2pdf-signing && cd ~/.local/share/md2pdf-signing
   openssl req -x509 -newkey rsa:4096 -sha256 -days 1095 -utf8 -keyout md2pdf-codesign.key -out md2pdf-codesign.crt -subj "/CN=Rémi Cohen-Scali/O=md2pdf" -addext "basicConstraints=critical,CA:false" -addext "keyUsage=critical,digitalSignature" -addext "extendedKeyUsage=critical,codeSigning"
   ```

   The `openssl` commands of this procedure are each on one line on
   purpose: a space pasted after a line-continuation backslash cuts the
   command in two, and `openssl` then only answers
   `req: Use -help for summary.`

2. Make the PFX file that holds the key and the certificate together, which
   is what `signtool` reads. `openssl` asks for the key's passphrase, then for
   an export password: that password is `WINDOWS_SIGNING_PFX_PASSWORD`.

   ```sh
   openssl pkcs12 -export -inkey md2pdf-codesign.key -in md2pdf-codesign.crt -name "md2pdf code signing" -out md2pdf-codesign.pfx
   ```

3. Make the public certificate, in the DER form Windows imports, and read its
   SHA-256 fingerprint:

   ```sh
   openssl x509 -in md2pdf-codesign.crt -outform DER -out md2pdf-codesign.cer
   openssl x509 -in md2pdf-codesign.crt -noout -fingerprint -sha256
   sha256sum md2pdf-codesign.cer
   ```

   `openssl` prints the fingerprint in capitals, with a colon between bytes
   (`65:97:...`). `sha256sum` prints the SHA-256 of the `.cer` file in
   lowercase without colons, which is the form `Get-FileHash` gives to users;
   it is the same value as `openssl`'s, colons removed, letter case aside.

4. Store the PFX (encoded in base64) and its password as secrets; the second
   command asks for the password:

   ```sh
   base64 -w0 md2pdf-codesign.pfx | gh secret set WINDOWS_SIGNING_PFX --repo rcoscali/md2pdf
   gh secret set WINDOWS_SIGNING_PFX_PASSWORD --repo rcoscali/md2pdf
   ```

5. Commit the public certificate, and only it, as
   `packaging/windows/md2pdf-codesign.cer`:

   ```sh
   cp ~/.local/share/md2pdf-signing/md2pdf-codesign.cer packaging/windows/
   ```

   From then on, the `windows` job fails the release if the MSI is signed by
   another certificate than this file's, and publishes the file next to the
   packages, so that administrators can trust it. Until the file is
   committed, the job signs all the same and logs that it did not check the
   thumbprint.

6. Publish the fingerprint in the README. In its Windows section, in the
   subsection "Verify the download", replace the sentence that says that no
   certificate is published by the 64 hexadecimal digits that `sha256sum`
   printed in step 3 (a note saying that they are the SHA-256 of
   `md2pdf-codesign.cer`). Users compare the file they download with it, and
   `tests/test_windows_packaging.py` fails if the README does not contain the
   SHA-256 of the committed `.cer`. Also give the fingerprint to people you
   know directly: the README and the release are both served by GitHub, so
   they are not an independent confirmation.

At each release the `windows` job writes the PFX to a temporary file, signs
the MSI with `signtool` (SHA-256, with an RFC 3161 timestamp from
`http://timestamp.digicert.com`), deletes the PFX, and checks that the MSI
carries an intact signature. The timestamp keeps the signature of a published
MSI verifiable after the certificate has expired.

What this signature gives, and what it does not. The certificate is
self-signed, so it proves the integrity of the MSI and its origin (the holder
of the key signed it) only on workstations where it has been installed in the
`Root` and `TrustedPublisher` stores. To trust it on a workstation, run
PowerShell as administrator, with the `.cer` file downloaded from the release:

```powershell
Import-Certificate -FilePath md2pdf-codesign.cer -CertStoreLocation Cert:\LocalMachine\Root
Import-Certificate -FilePath md2pdf-codesign.cer -CertStoreLocation Cert:\LocalMachine\TrustedPublisher
```

On a fleet, deploy it the same way through Group Policy or Intune. On any
other workstation Windows still reports an unknown publisher, and SmartScreen
still warns. The README tells users how to check and trust it.

Renewal. The certificate lasts three years (`-days 1095`). Before it
expires, repeat steps 1 to 6 with a new key: first move the old
`md2pdf-codesign.*` files of the private directory aside, since the commands
write files of the same names. Replace the two secrets and
`packaging/windows/md2pdf-codesign.cer`, and replace the fingerprint in the
README (step 6). Workstations must then import the new `.cer`.

## One-time setup: SignPath Foundation

[SignPath Foundation](https://signpath.org/) signs open-source projects'
releases with a certificate it holds, so that Windows shows the publisher
without anyone importing a certificate. Once `SIGNPATH_API_TOKEN` exists, it
takes precedence: the `windows` job signs with SignPath and ignores
`WINDOWS_SIGNING_PFX`, even if it is still set.

1. Apply for the project to the SignPath Foundation, and follow its
   conditions. When the application is accepted, SignPath creates your
   organization and a project.
2. Install the SignPath GitHub app on the repository, and connect GitHub as a
   trusted build system in the SignPath project, as described in
   <https://docs.signpath.io/trusted-build-systems/github>.
3. In SignPath, define for the project:
   - a signing policy for releases (its slug, for instance `release-signing`),
     whose approval may be manual: the job waits up to one hour (3600 seconds)
     for the signing request to be completed;
   - an artifact configuration whose root is a `<zip-file>`, because the
     workflow uploads the MSI as a GitHub artifact, which GitHub zips. It
     contains `<msi-file path="md2pdf-*-windows-x64.msi"><authenticode-sign/></msi-file>`.
4. In the repository, set the secret and the variables. `gh variable set`
   asks for each value, which you read in SignPath:

   ```sh
   gh secret set SIGNPATH_API_TOKEN --repo rcoscali/md2pdf
   gh variable set SIGNPATH_ORGANIZATION_ID --repo rcoscali/md2pdf
   gh variable set SIGNPATH_PROJECT_SLUG --repo rcoscali/md2pdf
   gh variable set SIGNPATH_SIGNING_POLICY_SLUG --repo rcoscali/md2pdf
   gh variable set SIGNPATH_ARTIFACT_CONFIGURATION_SLUG --repo rcoscali/md2pdf
   ```

   `SIGNPATH_API_TOKEN` is the API token of a SignPath user allowed to submit
   to that project and policy. `SIGNPATH_ARTIFACT_CONFIGURATION_SLUG` is
   optional: if it is not set, SignPath uses the project's default artifact
   configuration. The other three are required.
5. Once releases are signed by SignPath, `packaging/windows/md2pdf-codesign.cer`
   is no longer the signer, and the release no longer publishes it next to
   the packages. Remove it from the repository, with its fingerprint in the
   README (step 6 of the previous section), and delete the two
   `WINDOWS_SIGNING_PFX` secrets (`gh secret delete NAME --repo
   rcoscali/md2pdf`).

The job downloads the signed MSI, requires that Windows reports its
signature as `Valid`, and replaces the unsigned MSI with it before the smoke
test.

## Secrets and variables of the Windows release

| Name | Kind | Holds | Without it |
|---|---|---|---|
| `SIGNPATH_API_TOKEN` | secret | SignPath API token | SignPath is not used |
| `SIGNPATH_ORGANIZATION_ID` | variable | SignPath organization ID | needed with the token |
| `SIGNPATH_PROJECT_SLUG` | variable | SignPath project | needed with the token |
| `SIGNPATH_SIGNING_POLICY_SLUG` | variable | SignPath signing policy | needed with the token |
| `SIGNPATH_ARTIFACT_CONFIGURATION_SLUG` | variable | SignPath artifact configuration | optional: the project's default |
| `WINDOWS_SIGNING_PFX` | secret | base64 of the PFX | the maintainer's certificate is not used |
| `WINDOWS_SIGNING_PFX_PASSWORD` | secret | the PFX's password | needed with the PFX |
| `WINGET_TOKEN` | secret | classic token, scope `public_repo` | the `winget` job does not run |

With none of the signing secrets, the MSI is published unsigned. Since
2026-12-05 the maintainer's own certificate is configured
(`WINDOWS_SIGNING_PFX`, `WINDOWS_SIGNING_PFX_PASSWORD`, and
`packaging/windows/md2pdf-codesign.cer` in the repository), so the MSI is
signed with it; SignPath is not configured.
