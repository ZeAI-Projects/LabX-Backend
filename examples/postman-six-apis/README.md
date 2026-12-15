# LabX: six APIs in Postman

Prepared 15 December 2026 for the restructured backend and the two supplied test accounts.

## Import these four JSON files

1. `LabX-Six-APIs-Read-Checks.postman_collection.json`
2. `LabX-Six-APIs-Manual-Writes.postman_collection.json`
3. `LabX-Sriram-Six-APIs.postman_environment.json`
4. `LabX-Deshikh-Six-APIs.postman_environment.json`

Select **LabX - Sriram - Six APIs** or **LabX - Deshikh - Six APIs** in Postman's active environment
selector. Leaving **No Environment** selected will skip requests with an explanation in the Postman Console.
Requests inherit **No Auth** from the collection for these local development servers.

| Account | Caller UUID | Base URL |
| --- | --- | --- |
| Sriram | `31b3e1f7-b781-49d9-9139-8bc18d336eaa` | `http://127.0.0.1:8080` |
| Deshikh | `8e8f55d4-0f9c-4b79-86ea-0f59a4b99ded` | `http://127.0.0.1:8082` |

The environments include both account IDs. Each environment connects to a server configured for its
account. Changing a UUID variable alone does not change the authenticated caller.

## Run the read checks first

Run the **Read Checks** collection in order. It contains 32 GET requests: health, Profile, Founder Passport,
all four Leaderboard modes, search/filter cases and Filter dropdown options. Labelled 400/404/422 cases
are intentional validation tests. Empty domain rankings and dropdown lists can be valid for the current data.

The first Profile read captures the username for subsequent Passport checks and refreshes the name search.
Select the other environment and run again to check both supplied accounts.

## Send write requests individually

The **Manual Writes** collection changes the selected real test account. Its requests are intended for
individual sends, with the inputs reviewed before each write.

Profile folder:

1. Capture the current profile once before editing.
2. Change the display name using `new_display_name` in the selected environment.
3. Verify the saved name.
4. Restore the captured original name. Do not repeat the capture between steps 2 and 4.
5. For avatar upload, choose a PNG/JPEG up to 512 KiB in `Body > form-data > avatar_image`, keep `profile`
   as `{}`, and save the request after selecting the file. Expected success is 200.
6. Remove avatar only when intended; this clears the reference and does not restore an earlier avatar.

The previously observed avatar blocker was the missing `profile-media` storage bucket. A 503 response
remains a storage failure. The successful-upload assertion still expects 200.

Founder Passport folder:

1. Inspect the existing application before editing.
2. Save a partial draft: expected **200**. This updates the existing application in place and sets its
   status to draft. It does not restore earlier application or review data.
3. Verify the draft.
4. Before submitting, fill `passport_contact_email` and `passport_country` in the active environment.
   Review `passport_legal_name` and `passport_founder_story`, which contain sample test values.
   Optionally set `passport_linked_project_id` to an active project owned by the selected account.
5. Select a local PDF/PNG/JPEG in the submission request's `evidence_files` field, then save the request.
   Limits: 1 MiB per file, three files and 2 MiB combined including existing evidence. A working private
   `passport-evidence` storage bucket is required. Let Postman generate the multipart Content-Type.
6. Send Submit: expected **202 Accepted**. The multipart body includes `applicant_confirmation: true`.
   The following GET verifies the application entered submission/review. Evidence download links require
   working private storage. Approved, issued, revoked or ambiguous historical applications may return 409.

The collections contain no credentials, private account emails, or preselected local file paths.
Missing required submission values and missing name backups are skipped before sending using
[Postman's pre-request skip API](https://learning.postman.com/docs/tests-and-scripts/write-scripts/postman-sandbox-reference/pm-execution/).
Select the upload files yourself; an absent or invalid file can produce 422.

## API coverage

| API | Collection |
| --- | --- |
| `GET /api/v1/profiles` | Read Checks and Profile verification requests |
| `PUT /api/v1/profiles` | Manual Writes: Profile |
| `GET /api/v1/founder-passport` | Read Checks and Passport verification requests |
| `POST /api/v1/founder-passport` | Manual Writes: Passport draft and submission |
| `GET /api/v1/leaderboard` | Read Checks: Leaderboard |
| `GET /api/v1/filter` | Read Checks: Filter |

## Local server commands

From the `LabX-Backend` directory, use one terminal per account if the servers are not already running:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_postman_account --account sriram --port 8080
```

```powershell
.\.venv\Scripts\python.exe -m scripts.run_postman_account --account deshikh --port 8082
```

These launchers use the configured database and storage and do not exercise Supabase sign-in.
The pack is a set of Postman requests; it does not include a standalone backend.

## Verification

The read requests passed against both local servers: **64 requests, 384 assertions, zero failures**, using
an HTTP/JavaScript harness rather than Postman's own runner. Results are in
`verification/read-check-results.json`; this is not a collection to import. The collection JSON files are
validated against the Postman v2.1 schema and all request scripts are compiled. Manual writes are prepared
for you to execute and are not sent to the real accounts while building the pack.
