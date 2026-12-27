# Changes

## 0.2.2 - Unreleased

The install instructions keep setup in the unpacked folder even when the shell has a search path for directories.

## 0.2.1 - 2026-12-26

- With `diff.relative` enabled, running `runewarn-git` from a subfolder
  could miss changes elsewhere in the repository. Check staged changes
  or the same commit range again with 0.2.1.
- Ignore `GIT_LITERAL_PATHSPECS`. It could make an exclusion or the
  pre-commit hook skip every file.

## 0.2.0 - 2026-12-26

- Add optional unproved archives for Apple silicon, Intel Macs, ARM64 Linux
  and older x86-64 Linux processors. See [installation](docs/portable.md).
- The proved x86-64 Linux archive ships independently.
- Avoid repeated scans of long lines with order marks and of line ranges. A made-up one of 390 KB with
  order marks took 34 seconds, and one of 1 MB with every other line changed
  11 seconds. JSON for 790 KB of marks at a long path took 1 GB, and such a file
  gives exit 2 now.

- Use the scanner's --wide with runewarn-git to find nonbreaking spaces on
  added lines. Select source paths to keep intentional spacing in translations.
- Text and GitHub annotations give one example of each reason on a mixed
  line. JSON and SARIF keep their format. The default set is unchanged.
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
