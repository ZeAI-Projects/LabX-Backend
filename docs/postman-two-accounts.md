# Check Profile, Leaderboard and Filter in Postman

Prepared for the current supplied test accounts on **15 December 2026**.

Import these files using Postman's Import action:

- [Read checks collection](../examples/LabX-Two-Accounts.postman_collection.json)
- [Sriram environment](../examples/LabX-Sriram-Local.postman_environment.json)
- [Deshikh environment](../examples/LabX-Deshikh-Local.postman_environment.json)
- Optional: [manual profile edits](../examples/LabX-Profile-Manual-Edits.postman_collection.json)

Select **LabX - Sriram - Local** or **LabX - Deshikh - Local** as the active environment.
The top-right selector must not say **No Environment**; otherwise `{{base_url}}` remains
unresolved and Postman reports `ENOTFOUND {{base_url}}`. Import both environment files.
Leave requests on **Inherit auth from parent**; the collections use **No Auth**.
Run the read collection in order, or send **My profile** first and then individual requests.
The 29 requests are GET-only. Expected 400, 404 and 422 responses are successful validation tests.

| Environment | Base URL | Caller UUID |
| --- | --- | --- |
| Sriram | `http://127.0.0.1:8080` | `31b3e1f7-b781-49d9-9139-8bc18d336eaa` |
| Deshikh | `http://127.0.0.1:8082` | `8e8f55d4-0f9c-4b79-86ea-0f59a4b99ded` |

Both environments include both supplied UUIDs. `expected_user_id` is the selected caller;
`other_user_id` is the other supplied founder. Requests labelled unknown/malformed use
deliberately invalid test values and are not additional real accounts.

Each port runs a separate local development process with the corresponding caller.
Changing `expected_user_id` in Postman does not sign in as another account.
The two environments select different servers; they contain no credentials or tokens.

## Start or restart the local servers

From the `LabX-Backend` directory, open two terminals and run one command in each:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_postman_account --account sriram --port 8080
```

```powershell
.\.venv\Scripts\python.exe -m scripts.run_postman_account --account deshikh --port 8082
```

Keep both terminals open. Ctrl+C stops that server. If a port is already running, use
the existing process or stop it before starting another. The launcher reads the selected
account's email from the configured database, uses the existing development authentication
mechanism, and binds only to `127.0.0.1`. It does not edit `.env` or seed accounts.
The configured database and Supabase storage remain in use.
If a server is already using port 8080, starting `python main.py` on that port again can
fail. Check `http://127.0.0.1:8080/health` or `http://127.0.0.1:8082/health` first.

## What the collection checks

- Profile: own identity, both public profiles, private-field redaction, explicit own-ID public
  view, unknown accounts, malformed IDs and unsupported parameters.
- Leaderboard: Global/Domain LabX and Pulse, current-user markers, points ordering, consecutive
  ranks, name search, no matches, stage/level filtering and invalid parameters.
- Filter: all option groups, current-user selector, domain/stage combinations, another-user
  rejection, malformed/repeated/unknown parameters and ordered level choices.
- Responses: expected status, matching request IDs and `Cache-Control: no-store`.

For direct requests, use GET with an empty body:

```text
{{base_url}}/api/v1/profiles
{{base_url}}/api/v1/profiles?profile_id={{other_user_id}}
{{base_url}}/api/v1/leaderboard?leaderboard_scope=global&type=labx
{{base_url}}/api/v1/leaderboard?leaderboard_scope=global&type=labx_pulse
{{base_url}}/api/v1/leaderboard?leaderboard_scope=domain&type=labx
{{base_url}}/api/v1/leaderboard?leaderboard_scope=domain&type=labx_pulse
{{base_url}}/api/v1/filter
{{base_url}}/api/v1/filter?leaderboard_scope=domain&stage=Build
```

The supplied accounts currently have incomplete assessments and zero points. Their domain
rankings are empty. The checked database also returns empty stage/level and event category/
location options. A 200 response with those empty lists is expected with this data.
Sriram's current stored display name is **Profile Test**; Deshikh's is **Deshikh Raaj**.
The **My profile** request refreshes the environment's search term from the current name.
Tests do not depend on fixed ranks, points totals, or the number of founders.

When eligible domain options exist, copy a UUID from `data.leaderboard.domains[].value` in
the Filter response and add `domain=<UUID>` to Leaderboard or Filter. Repeat `domain`
for multiple IDs. Do not use comma-separated IDs or assume every shared project domain
is eligible for the leaderboard.

## Optional profile edits

These requests change the selected real test account. Send them individually:

1. Send **Capture current profile before edits** once to save the original display name.
2. Set `new_display_name` in the selected environment, then send **Change display name**.
3. Send **Verify name persists**.
4. Send **Restore original display name** to undo that name change.
5. For **Upload avatar**, select a PNG/JPEG file no larger than 512 KiB in `avatar_image`.
   Keep the `profile` form field as `{}`. Let Postman set the multipart Content-Type.
   Save the request after choosing the file; the collection runner uses the saved request.
   Use the currently edited request tab; an older duplicate tab may have no file selected.
6. **Remove current avatar** sets the avatar to null; it does not restore a previous avatar.

Do not re-run the capture request between changing and restoring the name. Read-only checks
do not overwrite the saved original. Only display name and avatar are editable under the
current contract. Username, email, bio and other unsupported fields cannot be saved.
Storage uploads require valid existing Supabase storage configuration.

## Current avatar upload blocker

The inspected upload passed file validation but received HTTP 503 with
`The file could not be stored.` The local `SUPABASE_URL` was corrected from its `/rest/v1/`
path to the project root and both local servers were restarted. The configured
`profile-media` Storage bucket is still missing. Automatic approval review blocked its
creation because it would create publicly readable avatar storage; explicit approval is
pending. These files do not create that bucket or change storage permissions.

The upload request stays in the separate manual collection, labelled **storage setup required**.
Its expected successful response remains HTTP 200. Do not change the assertion to accept
503 as success. An absent file, wrong type or oversized file can separately cause HTTP 422.
The updated test output includes the backend's error message when the status is unexpected.
Name edits, profile reads, leaderboard and filter checks do not require an avatar bucket.

These local servers do not verify Supabase login or token permissions. For authenticated
testing, use the normal server with `AUTH_ENABLED=true` and a signed-in account's access
token; changing Postman Authorization alone does not enable authentication on these launchers.
