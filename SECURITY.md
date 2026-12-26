# Security

The program reads the files that it is given. It writes nothing and uses no network. The scripts for GitHub and pre-commit download it.
A report is wanted for:

- a change that hides a character of [the set](specs/Lib.antt) from the check, and exit 0 without a word about it;
- anything in a pull request that is run or expanded by the Action or the hook;
- an archive that is used although its checksum is another one;
- the name of a file that changes what a terminal or a GitHub log shows.

Not a vulnerability: that a file which is made for it takes long or needs much memory. Tell us all the same.

Please use "Report a vulnerability" on the Security tab of the repository, which is private, and don't open a public issue before there is a
fix. Say the version, what you called and what you saw. Only the latest version is maintained.
