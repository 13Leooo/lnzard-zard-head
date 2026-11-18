# Approved face-armor design

Read `docs/head-front-complete-approved.md` before changing any ZARD HEAD model. It is the current unified approval record; retain the older face/right approval history.

- Prototype03 is the user-approved final face-armor design. Preserve the master `artifacts/face-armor-prototype-v3/zard-face-armor-prototype-03.blend` byte-for-byte. Do not overwrite or regenerate it.
- Freeze `CentralArmor`, `RightWedgeArmor`, and `LeftWedgeArmor`, including their transforms and evaluated shape. Do not alter them without an explicit user instruction authorizing that design change.
- The central upper point is intentional. Do not remove, flatten, round, or classify it as an error. A future crown cover is intended to originate at it and cover the side armor; do not build that cover without a task requesting it.
- The right C-fit ring/support design is now user-approved at `affae0d`. Read `docs/right-eye-approved-design.md`. Preserve `artifacts/right-eye-fit-prototype-c/zard-right-eye-fit-prototype-c.blend` byte-for-byte and freeze `EyeR_OuterRing` / `EyeR_AnnularSupport`, including evaluated shape and transforms.
- Both eye rings and supports are now user-approved completed designs. Freeze `EyeL_OuterRing` / `EyeL_AnnularSupport` as well as the approved right and all three armor parts. Preserve `artifacts/bilateral-eye-fit/zard-bilateral-eye-fit.blend` byte-for-byte as the future design baseline. No shape, position or size changes without explicit user authorization. Physical fastening, strength and manufacturing tolerances remain unverified.
- After future work, run the unified guard: `blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_head_front.py -- --candidate /absolute/path/candidate.blend`. All 7 protected parts must remain unchanged. Existing individual guards remain available.
- Also run `blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_right_eye.py -- --candidate /absolute/path/candidate.blend` after future model changes.
- Run `blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_face_armor.py -- --candidate /absolute/path/candidate.blend` after future model changes. This also verifies the immutable master hash.
- Do not change or merge PR #3.

## Approved mouth and chin

- Read `docs/mouth-jaw-04-approved.md` before further modeling. Prototype04 is the approved mouth/chin baseline. Preserve that blend and all earlier blends byte-for-byte, and freeze `MouthMesh02`, `MouthFrame02`, and `ChinArmor04`.
- Run `blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_mouth_jaw.py -- --candidate /absolute/path/candidate.blend`. The guard also checks the seven approved face and eye parts.
