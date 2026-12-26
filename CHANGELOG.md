# Changes

## 0.2.0 - 2026-12-26

- A small file can no longer hold up a check. A made-up one of 390 KB with
  order marks took 34 seconds, and one of 1 MB with every other line changed
  11 seconds. JSON for 790 KB of marks at a long path took 1 GB, and such a file
  gives exit 2 now.
- Use the scanner's --wide with runewarn-git to find nonbreaking spaces on
  added lines. Select source paths to keep intentional spacing in translations.
- Text and GitHub annotations give one example of each reason on a mixed
  line. JSON, SARIF, the default set and exit rules are unchanged.
- On GitHub, get a notice when Git may start treating a file as binary.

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
