# Maintaining the ossi source set

Use the `lineage-24.0` branch. Keep each change in the repository that owns
it. Include the affected board path, upstream reference, test command and
result. Identify any behavior that still requires device testing. Keep
credentials, device-specific data, dumps and build products out of commits.

## Updating the lock

1. Start from a clean sibling checkout. Submit driver, device or HAL changes
   to the corresponding source repository. Preserve third-party notices.
2. Update the relevant 40-character Git commit in [sources.lock](sources.lock)
   once the corresponding commit is available on that repository's branch.
   Keep the four sibling names unchanged. The manifest commit identifies
   the matching lock, patches and vendor build metadata.
3. Verify from a new folder using `python3 checkout.py` and `bash test.sh`.
   Existing or edited sibling checkouts are never reset by the helper.
4. For platform changes, keep [default.xml](default.xml) and the bases in
   [platform.tsv](patches/platform.tsv) consistent. Generate a full-index
   Git diff on the exact base and update its SHA-256 in the TSV. This format
   supports edits and new regular files with mode 100644. Include new
   paths in the diff and check the replay. Renames, deletions and mode
   changes require separate support.
5. Run `python3 prepare.py replay "$WORK"` to reconstruct each touched file
   from the base Git objects and check the output blob IDs in a temporary
   directory. Run `python3 prepare.py verify "$WORK"` on the assembled
   workspace. Before every release run `python3 prepare.py inventory "$WORK"`.
   It checks every pinned project HEAD, the patched files and other tracked
   or untracked edits. Ignored build files and paths outside the platform
   projects are excluded. Reinstall changed sources in an isolated checkout.
6. For a new input set, update the extraction recipes and final SHA-256
   values together. Recheck both the private profile and the trimmed Mali
   graph when adding a new dependency. Never upload the extracted inputs.

## What to test

Run the host tests before large downloads. For a functional change, build the
target-files and check the actual archive with `verify-target.py`. Record the
GPU selection, variant and exact source pins. On a test handset distinguish
new installs, upgrades and reboots. For recovery changes check display, keys,
USB, signed sideload and boot. For power changes confirm both entry and
resume, including Wi-Fi and sensor availability. Keep a known-good recovery
path available.

At release time verify the signed archive and the OTA with a previously
trusted certificate. A successful compile alone says nothing about on-device
behavior. Track outstanding coverage in [STATUS.md](STATUS.md).

## Reporting issues

Open a report in the manifest repository with a reproducible sequence and a
small redacted log excerpt. Omit serial numbers, SIM identifiers, keys, full
logs and private images. For a security issue, use a private reporting option
if available. Avoid posting sensitive details in public issues.

## Official submission preparation

Follow the [LineageOS contribution rules](https://wiki.lineageos.org/submission_expectations)
and [AI policy](https://github.com/LineageOS/charter/blob/main/ai-coding-assistants.md).
Preserve original authorship and Gerrit Change-Ids. Add `Assisted-by: LLM`
to each commit that involved AI assistance. Keep human review and testing
records, including the additional human review for fully generated contributions.
The [submission checklist](https://github.com/dingdang66686/android_device_oplus_ossi/blob/lineage-24.0/docs/submission.md)
tracks remaining work. No official support is implied.
