# LabX Postman pack - current test accounts

Prepared 15 December 2026 for Profile, Leaderboard and Filter.

## Import and run

1. Extract the ZIP.
2. In Postman, click Import and select these three files from `examples`:
   - `LabX-Two-Accounts.postman_collection.json`
   - `LabX-Sriram-Local.postman_environment.json`
   - `LabX-Deshikh-Local.postman_environment.json`
3. Select **LabX - Sriram - Local** or **LabX - Deshikh - Local** in the top-right
   environment selector. Do not leave it on **No Environment**.
4. Open **LabX - Profile, Leaderboard and Filter - Read Checks** and run it in order.
   There are 29 GET requests: server health plus Profile, Leaderboard and Filter folders.
5. Select the other environment and run the same collection again.

Requests inherit **No Auth**. These are local development servers, not real login tests.
The local servers were responding when this pack was prepared. The backend must remain
running on this same computer. This ZIP contains Postman files, not a standalone backend.

| Supplied account | UUID | Local server | Current display name |
| --- | --- | --- | --- |
| Sriram | `31b3e1f7-b781-49d9-9139-8bc18d336eaa` | `http://127.0.0.1:8080` | Profile Test |
| Deshikh | `8e8f55d4-0f9c-4b79-86ea-0f59a4b99ded` | `http://127.0.0.1:8082` | Deshikh Raaj |

The first Profile request verifies the caller UUID. An environment variable does not
change the caller by itself: each environment connects to its corresponding local server.
The first Profile request also refreshes the search term from the stored display name.

Expected 400, 404 and 422 cases are deliberately labelled. They pass when the stated
error status is returned. Empty domain leaderboards and stage/level option lists are
expected with the current records. The accounts have incomplete assessments and zero points.

## Optional profile edits

Import `examples/LabX-Profile-Manual-Edits.postman_collection.json` separately and send
requests individually. Requests 01-04 capture, change, verify and restore the display name.
Request 06 clears the selected profile's avatar reference.

Request 05, avatar upload, is labelled **storage setup required**. The configured
`profile-media` bucket is missing, so successful upload is currently blocked. Creation
of public avatar storage was rejected by automatic approval review and awaits explicit
approval. The expected success status remains 200; 503 is a storage failure.
No storage resources or permissions are changed by importing these files.

Once storage is ready, select a PNG/JPEG up to 512 KiB, keep the `profile` form field as
`{}`, save the request after selecting the file, and send it individually. File selections
are local to your computer and are not included in this pack.

## Verification and further help

The read requests and their JavaScript assertions were executed against both local
servers: **58 requests, 344 assertions, zero failures**. The supplied verification JSON
contains the results. This validation used an HTTP/script harness, not Postman's own runner.
The manual edit requests were not executed while preparing this pack.

See [the full guide](docs/postman-two-accounts.md) for server restart commands, all endpoint
examples, public-profile behaviour, multipart upload instructions and troubleshooting.

No passwords, API keys, access tokens, private account emails or local image files are included.
