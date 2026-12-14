# Xbox cloud sync: what is sent, and where

STUMF starts `xboxlab/xbox/broker.ps1` inside the Xbox app's own package with `Invoke-CommandInDesktopPackage`, as the current user, never elevated. The broker uses the Xbox app's sign-in library to sign requests for the account already signed in there. STUMF talks to it over a named pipe that only the current Windows user can open. No password, token or cookie reaches STUMF or the disk.

The broker refuses everything except:

- `GET https://profile.xboxlive.com/users/me/profile/settings` (one identity check at start-up)
- `GET https://titlehub.xboxlive.com/users/xuid(<you>)/titles/titleid(2035456122)/…` (GTA VI's entry)
- requests under `https://titlestorage.xboxlive.com/connectedstorage/users/xuid(<you>)/scids/<GTA VI>`. `DELETE` is only allowed for releasing the save lock.

Uploaded bytes go directly to the one-time `*.blob.core.windows.net` address that the storage service returns for each new file. Those requests carry no credentials and use no proxy.

## A send, step by step

1. Take the account's save lock (`PUT …/lock`).
2. Re-read the slot's file list and version tag. Stop if either changed since the download.
3. Upload each new file under a fresh ID (`POST …/atoms/<id>`, then block uploads, then commit).
4. Point the slot at the new files (`PUT …/savedgames/<slot>` with `If-Match` on the version tag).
5. Read the slot back and compare every file's SHA-256 with what was sent.
6. Release the lock.

The original cloud files were already saved to the vault at download time.

## Put the originals back

Each pull also writes a restore point to `<vault>/cloud-originals/`: which vault backups hold that pull's files, their
SHA-256, and a one-way tag of the Xbox account (a salted SHA-256, never the account id). Every send made from that pull
is noted on the restore point. **Put the originals back**:

1. Re-checks each vault backup against its manifest and its recorded SHA-256. A damaged backup stops it; nothing is sent.
2. Refuses if the signed-in account isn't the one the copy was pulled from.
3. Pulls the slot as it is now and backs it up as a new restore point, so the restore can itself be undone.
4. Sends the original files with the same guarded upload as any send (lock, unchanged check, `If-Match`, read-back).

It only replaces the files of a slot that still exists in the cloud. Like the rest of this flow it is tested against a
simulated service only and has never run against a real Xbox.
