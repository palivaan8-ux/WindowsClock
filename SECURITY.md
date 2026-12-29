# Security policy

Clock for Windows is a local desktop application. It does not operate a server, send telemetry, or make network requests at runtime. We still take security and user-data safety seriously.

## Supported versions

| Version | Supported |
| --- | --- |
| 1.0.x | Yes — current release line |
| Earlier / unreleased forks | No |

Security fixes target the latest source on the default branch and, when applicable, the latest 1.0.x release. Only Windows 10/11 is in scope.

## Reporting a vulnerability

**Please do not report security vulnerabilities in public issues, pull requests, or discussions.**

Once the repository is published on GitHub, use its **Security → Report a vulnerability** form (GitHub private vulnerability reporting). Include:

- A short description of the issue and its potential impact.
- Affected version/commit and Windows/Python versions.
- Minimal reproduction steps or a proof of concept that does not harm others or expose real user data.
- Any suggested mitigation or fix, if you have one.

If private reporting is not enabled yet, contact the repository owner privately through a contact method listed on their GitHub profile and ask for a secure channel before sharing details. Do not open a public issue containing exploit details.

This is a volunteer open-source project: responses are best-effort and no specific response or remediation deadline is promised. Please allow time for investigation and a fix before public disclosure. Reporters who follow this policy will be credited unless they prefer otherwise.

Maintainers: enable **Private vulnerability reporting** in the repository's Security settings before announcing the project. Add a dedicated security contact here if you want one in addition to GitHub's form.

## In scope

Examples of issues worth reporting:

- A crafted or corrupt local `state.json` causing code execution, unexpected file access, or state corruption outside Clock's own data directory.
- Path-handling flaws in `WINDOWSCLOCK_DATA_DIR`, storage backup/recovery, or asset loading that let a local input make Clock read or overwrite unintended files.
- Supply-chain or build issues in the project's own scripts, requirements, or suggested CI workflow that could compromise contributors or users.
- Accidental introduction of network transmission, telemetry, or untrusted code execution in app code.

## Out of scope

- Vulnerabilities in Windows, Python, PySide6/Qt, tzdata, or other upstream software with no project-specific trigger. Report those to the upstream maintainer; tell us if Clock needs a workaround.
- Attacks that require an attacker to already run code or have write access as the same Windows user. Clock's local JSON is not encrypted or multi-user, and it is not designed to protect data from a compromised account or administrator.
- Physical access, social engineering, denial of service caused only by intentionally editing your own local state file, or missing hardening features unrelated to Clock's documented local-only behavior.
- Audibility, feature requests, or ordinary bugs; use the public issue templates for those.

## Safe harbor and research

Do not test against other people's computers or data, do not access data you do not own, and avoid privacy violations, destructive tests, or service disruption. Use a throw-away `WINDOWSCLOCK_DATA_DIR` and dummy sound backend when testing. We will not pursue action against good-faith research that follows this policy and applicable law.
