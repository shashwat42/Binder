# Binder identity

- App name: Binder; maintainer: shashwat42.
- Application ID and namespace: `io.github.shashwat42.binder`.
- Colors: blue, white, brown-grey goose details, and dark-grey `#2E2E32` backgrounds.
- Current artwork: `binder-master.png`, the approved diving goose with two visible
  feet, three white motion marks, and four connected spiral rings.

The binder cover is centered in icon canvases; the goose and motion marks extend
upward. Exports use one uniform scale, preserving the supplied artwork's proportions,
with additional padding for Android masks. This replaces the earlier peeking-goose
and floating-neck variants, which remain only as design history.

The color artwork is used directly, not redrawn as vector paths. Android uses padded
PNG foreground/monochrome resources and a cropped alpha-only notification icon.
The themed mask preserves the goose, motion marks, cover outline, rings, badge and two lines; Android chooses
its actual colors from the user's wallpaper. The displayed themed PNG is a preview; the goose uses a solid silhouette without faint internal lines.
The original Gander goose attribution and MIT notices remain preserved.

Run `/usr/bin/python3 scripts/make-brand-assets.py` with Pillow, PyGObject/librsvg and
pycairo to regenerate Android resources, launcher/mask previews, color/inverse lockups,
store icon and press assets. Rendering tools are needed only for regeneration, not
for an Android build. The master color PNG is never modified by the exporter.

The `.svg` icon/lockup files are compatibility wrappers referring to neighboring PNGs;
they are not standalone vector artwork. The standalone wordmark lettering retains its
existing vector outlines and is unchanged. Keep wrapper files beside their PNGs, or
use the PNGs directly. `binder-review.png` shows the current variations.

`binder-reference.png`, `binder-concept.png` and `components/` record design history.
The old `trace-brand-reference.py` is only for the historical reference board and
writes to `legacy-reference/`, preventing accidental replacement of approved assets.
Legacy Gander screenshots elsewhere in the repository are not current Binder captures.
Recapture them before store submission or marketing publication.
