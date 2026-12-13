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
