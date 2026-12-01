# Security policy

## Reporting a vulnerability
Please report security issues privately through GitHub's **Report a vulnerability** button
on the Security tab of this repository, not in a public issue.

## Leaked secrets or personal data
If you find a credential, personal address, or other private data committed here, report it
the same way. Rotating the secret matters more than rewriting history: assume anything pushed
to a public repo has been copied.

## What the repo checks
- `gitleaks` scans the full git history on every push and PR, and weekly.
- `scripts/check_leaks.py` flags local file paths, personal emails, STEP author fields,
  image EXIF metadata, hard-coded firmware credentials and KiCad local-state files.
- The same checks run locally as pre-commit hooks.
