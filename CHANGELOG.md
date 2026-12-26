# Changes

## 0.1.0 - 2026-12-26

First release.

- Check files and directories for Unicode 18 default ignorable characters
  and for characters that end a line in some languages only.
  Use --wide for extra spaces, controls and noncharacters.
- Report unexpected marks with a line, a column and a reason. Write text,
  JSON, SARIF or GitHub annotations. Count skipped files and old marks.
- Check added lines and new file names in staged changes or between commits. Provide a
  pre-commit hook and a GitHub Action for pull requests.
- Include the Rattle library, its contracts, proofs and tests.
