# Reproducibility and evidence verification

This guide separates the original Windows 11 experiment from a new, independently runnable integrity demonstration. It does not require the original evidence, forensic disk images, passwords, third-party recovery software, or university materials.

## Original experiment: evidence and limitations

| Question | Recorded method | Interpretation boundary |
| --- | --- | --- |
| Was the recovered JPEG the original file? | SHA-256 comparison of preserved and recovered copies | Matching hashes support content identity in the recorded test. |
| Did a failed scan prove permanent erasure? | Multiple recovery utilities were tested after a free-space overwrite. | No recovery by the tested methods does not establish universal erasure. |
| Was the recovered ODT the encrypted deletion target? | The hash of the recovered ODT matched the earlier unencrypted original, not the encrypted backup. | Prior data remnants are distinct from recovery of the targeted encrypted copy. |
| Did the deleted partition contain recoverable data? | An independent disk image was examined and the extracted PDF compared with its encrypted backup. | The discovery screenshot alone does not document extraction or hash verification. |

See the [historical findings](findings.md), [evidence register](evidence-register.csv), and [reviewed screenshots](../screenshots/README.md). The historical results are not independently repeated by the new utility.

## Reproduce the integrity demonstration

From the repository root, use Python 3.12 or a compatible Python 3 version. The comparison utility and its tests use the standard library only.

1. Compare the two identical synthetic text files:

    ```powershell
    python scripts/compare_file_integrity.py examples/synthetic-original.txt examples/synthetic-matching.txt
    ```

    Expected: JSON reports matching byte counts and SHA-256 digests, with `"match": true` and exit status 0.

2. Compare the original fixture with a different, same-length file:

    ```powershell
    python scripts/compare_file_integrity.py examples/synthetic-original.txt examples/synthetic-different.txt
    ```

    Expected: equal byte counts, different SHA-256 digests, `"match": false` and exit status 1. A mismatch is an expected result here, not a failure to run.

3. Run the offline regression tests:

    ```powershell
    python -m unittest discover -s tests -v
    ```

    The tests cover a known SHA-256 value, distinct matching files, same-length different files, empty files, streaming beyond one read buffer, invalid inputs, simulated metadata changes during hashing, differing path-versus-descriptor metadata, a simulated reopened-path identity change, example CLI outcomes, and CLI error handling.

## Use with independently saved, authorized files

Use a preserved baseline and a candidate recovered copy on storage you control. Keep the baseline and recovered copy separate. Do not run recovery or integrity tools directly against evidence media when a validated forensic copy is needed. Keep actual evidence and private hashes out of the public repository unless separately reviewed and approved.

The comparison returns byte counts and digests without including the files' paths in successful JSON output. Exit codes are 0 for a match, 1 for a mismatch, and 2 for invalid or inaccessible inputs or a detected change during hashing. Error messages may contain local paths. Review outputs before publishing.

The program opens files for reading only. Reading can still affect access-time metadata depending on the filesystem. Comparing size, modification time, change time, and file identity through open file descriptors before and after reading and after reopening the path can detect some concurrent changes, but is not a write blocker or a guarantee of evidence immutability. SHA-256 equality strongly supports content identity but does not establish a complete chain of custody, source attribution, or the success of a particular recovery technique. The synthetic demonstration does not validate the two historical password-demonstration helpers.
