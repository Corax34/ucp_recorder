# Downloadable builds for each PR

`Publish PR releases` creates a separate GitHub prerelease for every published PR head from this project's maintained repositories. Each title names the PR, module version and commit; each release contains the installable `recorder-VERSION.zip` and its SHA-256 checksum. Updating a PR creates another immutable release, preserving older test results and downloads.

The workflow runs only by manual dispatch with one upstream PR number. A release that already exists for that head is skipped.

The workflow tests each selected commit on Windows and Linux with read-only permissions. A separate job packages clean source using the publisher script from the default branch. The write-enabled publishing job verifies the artifact identity and checksum and never executes PR code or its build scripts. No shared cache or secret is passed to PR tests. The current repository allowlist covers upstream and Krarilotus's fork; expanding publication to other contributors is an explicit maintenance decision.

The fork publishes its own releases; it cannot install workflows or publish releases in Corax's repository. Links from the upstream PRs point to these fork test builds. Publishing does not merge a PR or certify live replay/multiplayer behaviour. Read the README and changelog inside each version, since earlier stages have fewer features and safeguards.

The Windows and Linux test jobs must pass before packaging begins. A failed test keeps that head unpublished and is visible in Actions; dispatching the PR again retries it.
