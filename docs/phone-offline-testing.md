# Test on a disconnected phone

Before disconnecting, choose the assigned project and site and wait for **Ready
for offline collection**. Verify the app-files, project/site and device-saving
checks, last account sync, and waiting-report count. Reopen offline and confirm
these checks still pass. If readiness is incomplete, follow its explanation
while connected; do not clear storage containing unconfirmed reports.

On **My past reports**, check **Reports needing changes** across projects. Verify
manager instructions and the **Start correction** link. A superseded original
must disappear from this list without deleting its historical report.

Also test the new queue and upload recovery on both physical platforms:

1. Save two distinct reports using **Save to queue & start next** while offline.
   Reload, verify both remain, reconnect, and verify two distinct confirmations.
2. Interrupt a large photo upload, reload, reconnect, and confirm it resumes and
   produces exactly one report with matching evidence. Keep the page open for
   synchronization; background upload with the browser closed is not promised.
3. Return one report with feedback targeting a field and a photo. Check the
   worker inbox, evidence links, correction form and retained original history.
4. Request a password-reset email to a controlled inbox and open it on the phone.
   Confirm one-use/expiry handling and that earlier sessions require login again.

Queues are local to their account and device until confirmed, unlike a synced
active draft. Record storage failures and backup recovery; do not clear storage
to troubleshoot an unconfirmed queue.

Use a phone-reachable **HTTPS** deployment or trusted HTTPS proxy/tunnel to the
local Flask app. The phone must trust the certificate. `http://<laptop-IP>:5001`
is insufficient for GPS and service workers on a phone. To expose Flask to a local
HTTPS proxy, run `flask --app app run --host 0.0.0.0 --port 5001` from `backend`.
Keep `SECRET_KEY` stable across restarts so returning sessions remain usable.

Run `flask --app app seed` to create biochar, forestry, soil carbon, and cookstove
demo projects with sites assigned to farmer1 and projectmanager1. Use your saved
credentials, or create/assign a field worker in the admin dashboard.

1. On the phone, open the HTTPS site online and sign in as a field worker. Open
   the form, choose a project/site, and optionally allow browser location permission. Reload once
   online after the form first loads, giving its service worker time to install.
2. Enter the required data. Browser GPS is optional. Select distinct photos for every displayed
   evidence category (JPEG/PNG/WebP, no more than 10 MB each). Save draft and export
   a backup. Make sure the browser reports that the photos were saved.
3. Turn on airplane mode and explicitly turn off Wi-Fi and cellular data. Verify
   another uncached webpage cannot load. GPS may still work offline, although it
   can take longer; capture it before disconnecting if unavailable.
4. Reload the form at the same `/field` URL. The project, site, entered values,
   GPS, and saved-photo counts should return. Photo file pickers appear empty
   after reload; saved-photo counts indicate the stored evidence. Edit a value
   and save again while offline. The save status should indicate device-only saving.
5. Submit offline. The page should say the record is saved for retry, and lock
   the evidence fields. Reload offline again. It should still show the pending
   record and a Retry button. Do not clear browser storage.
6. Restore Wi-Fi or cellular. While the page is open it retries on the online
   event; press Retry if needed. If the login expired, sign in as the same worker
   and retry. After confirmation, the form clears and displays the record ID.
7. Sign in as the manager on a separate browser/device. Verify exactly one record
   appears and that its data, GPS, and all photos are correct. Repeat for each
   project type.

## Failure checks

- Missing photo GPS: omit browser GPS and use a photo without embedded GPS.
  Submission must succeed with a missing-GPS review flag. Browser GPS must never
  make that photo appear verified.
- Invalid data: try zero/negative quantities, fractional tree/stove counts, missing
  fields, and future dates. Correct them after rejection without losing photos.
- Missing photos: leave one category empty; submission must be blocked. Select
  the same file for both categories; the server must reject duplicate evidence.
- Interrupted connection: submit online and immediately disconnect. Either it
  confirms or retains a pending request. Reconnect and retry; there must be one
  activity with one set of photos. Disconnect timing alone cannot guarantee a
  lost response, so the automated tests also simulate a committed request whose
  acknowledgement is lost.
- Export/restore: export a draft with photos, change a field, then restore the
  backup while offline. Values and saved photos should return. A backup belonging
  to another account must be rejected. Pending submissions must be confirmed
  before restoring another backup.
- Session expiry: log out using another tab, then retry a pending record. It must
  remain saved. Sign back in as its original worker and retry successfully.

Record phone model, OS/browser version, project type, displayed record ID, and
pass/fail for each check. Automated tests verify recovery logic, but physical-phone
GPS, camera/file selection, certificate trust, browser storage eviction, and service
worker behavior still require this device test.

## Automatic account draft recovery

1. Online, enter an unfinished record with photos and GPS. Wait for **Saved to your
   account**. Do not submit it yet.
2. Sign in as the same worker in a second browser/device. The draft should restore
   without exporting or choosing a file. Verify values, GPS, and saved-photo counts.
3. On the first device, disconnect, edit a value and save. It should say it is saved
   on this device only. Reconnect with the form open; wait for the account-save status.
4. Reopen the form on the second device. The updated value should restore automatically.
5. To test conflicts, leave both devices open on the same revision, save an edit on
   one, then edit the other. The second device must preserve its copy and offer
   **Use account draft** or **Keep this device's draft**, rather than silently overwrite.
6. Submit and confirm the record, then reopen on another device. The matching account
   draft should be empty and the submitted record remain available to the manager.

A draft can restore automatically across devices only after it reaches the server;
offline-only changes remain on their original device until connection returns.

## Photo replacement, corrections, and exports

Check both an actual iPhone/Safari and Android/Chrome using a trusted HTTPS URL.
The automated mobile tests use Chrome emulation; they do not operate a real camera.

- Upload `.jpg`, `.JPG`, `.jpeg`, PNG and WebP from the gallery and device file picker.
  Try a 3-10 MB original phone photo. Try an unsupported HEIC file and an image over
  10 MB; show a clear error while keeping previously selected evidence.
- Use **Take a photo**. Verify that the rear-camera option is offered, and that
  canceling does not clear saved photos. Camera/gallery apps may strip GPS;
  verify the result instead of assuming every camera image is geotagged.
- Add two photos to one category. Preview and replace only the first; the second
  and other categories must remain unchanged. Remove a photo, reload offline,
  and confirm the removal persists. Retry selecting the same file after removal.
- Upload a photo with known coordinates inside and outside the saved site radius.
  Confirm each photo's result, distance, and evidence reference on the report.
- Have a manager reject a report with correction instructions. Open **Correct this
  report and replace photos**, edit a quantity and replace one image, then submit.
  Verify the original data/photos are unchanged, both reports are linked, and the
  corrected report needs a fresh review. Original reports with a correction do
  not contribute to the dashboard quantity total.
- Edit the original review from another device while a correction is open. The
  worker must retain edits/photos and get a stale-review explanation. A second
  submission of the same queued UUID must not create a duplicate correction.
- Add a worker issue and a manager issue. Resolve, dismiss, then reopen a flag.
  Require a resolution note for closing a flag. Check the timeline for the actor,
  time, old state, new state, and resolution note. An unrelated review must not
  change an earlier flag's resolver or resolution time.
- Download CSV and PDF on both devices. Open them and check custom fields, GPS
  results, review history, correction links, photo IDs, URLs and SHA-256 hashes.
  Evidence URLs require login and project/worker access; they are not public URLs.
- Sign in as a different worker and as an unassigned manager. They must not be
  able to download another worker's reports or evidence.

Record results separately for real devices; emulation alone is not a physical
phone sign-off. Include camera permissions, EXIF retention, iOS share-sheet
behavior, mobile PDF/CSV downloads, and storage eviction in the physical checks.
