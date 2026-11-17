# Approved face-armor design

Read `docs/face-armor-approved-design.md` before changing any ZARD HEAD model.

- Prototype03 is the user-approved final face-armor design. Preserve the master `artifacts/face-armor-prototype-v3/zard-face-armor-prototype-03.blend` byte-for-byte. Do not overwrite or regenerate it.
- Freeze `CentralArmor`, `RightWedgeArmor`, and `LeftWedgeArmor`, including their transforms and evaluated shape. Do not alter them without an explicit user instruction authorizing that design change.
- The central upper point is intentional. Do not remove, flatten, round, or classify it as an error. A future crown cover is intended to originate at it and cover the side armor; do not build that cover without a task requesting it.
- The right C-fit ring/support design is now user-approved at `affae0d`. Read `docs/right-eye-approved-design.md`. Preserve `artifacts/right-eye-fit-prototype-c/zard-right-eye-fit-prototype-c.blend` byte-for-byte and freeze `EyeR_OuterRing` / `EyeR_AnnularSupport`, including evaluated shape and transforms.
- The new bilateral-eye model contains a mirrored left-eye trial pending user review. Do not treat the left trial as approved. Continue work only within the user's next instruction. Physical fastening, strength and manufacturing tolerances remain unverified.
- Also run `blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_right_eye.py -- --candidate /absolute/path/candidate.blend` after future model changes.
- Run `blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_face_armor.py -- --candidate /absolute/path/candidate.blend` after future model changes. This also verifies the immutable master hash.
- Do not change or merge PR #3.
