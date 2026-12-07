# Verification record

Release preparation: 7 December 2026. Testing was stopped at the owner's request
to reduce load on the Mac and push the source first. This is an experimental
source snapshot, not a fully validated release.

## Evidence

- Recovered the owner's Desktop AirInk source; the folder contained no Git history.
- Original project notes record a build and additions on 22 November 2026.
  This is a recorded milestone, not proof of total development duration.
- Owner confirmed that hand drawing had already been verified.
- 11 existing logic tests passed in both the original environment and a newly
  installed Python 3.12.8 environment on macOS 27.0.1 arm64.
- Fresh installation of the pinned runtime/development dependencies succeeded;
  pip's dependency consistency check passed.
- Original-environment self-test loaded the MediaPipe model, processed a blank
  frame, and imported casting/OCR libraries. It returned no recognised text for
  its synthetic stroke, so this is not an OCR correctness result.
- Synthetic canvas rendering, resize, clear, and undo checks passed. The drawing
  render was inspected visually. No camera recording was used for this check.
- The recovered model and a fresh download from Google's versioned URL have
  identical SHA-256 hashes. The release downloader succeeded from scratch after
  adding a certificate bundle with TLS verification retained.
- Targeted text scanning found no credential-pattern matches or personal absolute
  filesystem paths in the prepared text files. No dedicated secret-scanning tool
  was available. This is not a guarantee that every possible secret was detected.

## Incomplete or unsuccessful checks

- Automated live camera check: initial desktop-service failure; retry encountered
  camera-permission delays and reported zero tracking events. This does not
  supersede the owner's separate confirmation that hand drawing works.
- Synthetic handwriting cleanup: restricted run produced no text; retry with
  macOS service access timed out after 45 seconds. OCR remains unverified.
- The focused local HTTP page/frame/access-key check passed; it did not contact
  a Chromecast. Full casting/device-discovery integration timed out after 20 seconds.
  Physical Chromecast and projector behaviour remain unverified.
- Photo-based grip integration was not run; required hand-photo fixtures were
  not included. Synthetic grip learning is covered by the logic suite.
- No fresh application bundle was built, signed, or notarized. Windows and Linux
  have not been validated. No real-world performance benchmark was measured.

## Release preparation changes

Added README, MIT source license, third-party notices, contribution instructions,
this verification record, a development dependency file, and a checksum-verified
model downloader. Updated ignore rules and corrected unsupported comment claims.
Strengthened the manual OCR check so an empty result or ineffective undo cannot
silently count as success; the revised check has not passed.

Excluded original build outputs, environments, caches, personal grip data,
model weights, and the planning document. Model weights are obtained separately.
No application feature rewrite or historical commit reconstruction was performed.

## Known limitations

Stopping a cast stops new frames, but the local HTTP server can serve its last
frame until AirInk quits. Quit to close the server. Casting is unencrypted and
intended only for trusted private networks. OCR, projector use, and shutdown
behaviour need a focused follow-up session when the machine is less busy.
