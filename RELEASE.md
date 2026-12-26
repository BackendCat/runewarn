runewarn 0.1.0 checks source files and Git changes for hard-to-see Unicode
characters. A report gives the file, line, column and character name.
For example, a zero width space inside a string can change a lookup.

- Use `runewarn src/` to check whole files. Use `runewarn-git` to check
  the added lines of your next commit.
- For pull requests and pre-commit, use the
  [two configurations](https://github.com/BackendCat/runewarn/tree/v0.1.0#github-actions).
  The Action needs a trusted workflow with read-only access and no checkout.
- Check the summary even when the command passes. Marks in listed emoji
  and other expected contexts can pass. Files can be skipped or read only
  in part. Use `runewarn --strict` on files that must contain no marks.

The archive is for Linux on x86-64-v3 (including AVX2). Follow the
[install instructions](https://github.com/BackendCat/runewarn/tree/v0.1.0#install)
to check its SHA-256 against the tag before extracting it. To check its
build provenance with the GitHub CLI, run
`gh attestation verify runewarn-0.1.0-linux-x86_64.tar.gz --repo BackendCat/runewarn`.

The library proves which raw spans it returns. File selection, context
tables and reports depend on tests. See the
[guarantees and limits](https://github.com/BackendCat/runewarn/blob/v0.1.0/docs/guarantees.md).
