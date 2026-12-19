# Gitea Backup Check · free preview

Did last night's Gitea ZIP contain a nonempty SQL file and repository entries? Check locally before a restore drill. No uploads, telemetry or extra packages. Tested with Python 3.12.

Unzip this release, open a terminal in its folder and try the synthetic tests. Then point the checker at a trusted copy of your own standard gitea dump ZIP.

    python -m unittest -v
    python backup_check.py "path/to/dump.zip"

Read the JSON status and exit code below.

* 0 checks_passed — structural and CRC checks passed. Still perform an isolated restore drill. SQL validity, consistency and completeness are unverified.
* 1 review — check missing components against your dump options. Empty installations and separate backups may trigger this.
* 2 failed — inspect the source and obtain another copy if damaged or unsafe.
* 3 incomplete — check readability, format and limits. Use standard single-volume ZIPs within 2 GiB and 100,000 entries. No tar.gz.

## Feedback and support

Open a repository issue with the status only. Never attach backups, logs, paths or credentials. Replies and account names are public. Participation is optional.

1. Did you actually run it on your own Gitea ZIP? What did you use before?
2. Would you buy a local scheduler with check history and failure notifications for a one-time RUB 990? Yes / no / unsure. Why?

The scheduler is a concept. No orders or payments are accepted.
