# How it works

## Dimensions

1. **Find the reference.** OpenCV detects the ArUco marker and refines its corners to
   sub-pixel precision. If several are visible, the largest is used.
2. **Map the plane.** Four corners of a square of known size define a homography from
   image pixels to centimeters on the table. A single pixels-per-cm ratio is correct only
   when the camera is exactly perpendicular to the table. The homography is correct at
   any tilt.
3. **Model the background.** A quadratic surface is fitted to the image border in Lab
   color space, rejecting outliers, to follow lighting gradients and vignetting.
4. **Segment.** Pixels that differ from that surface form candidate items. Tiny regions,
   regions cut off by the frame and the marker's own region are dropped. Each edge is then
   interpolated between pixels at half of the item's contrast, so that neither blur nor
   the pixel staircase of a rotated edge inflates it.
   If the marker lies on an outlined sheet or screen, items are first looked for on that
   surface against its own color. This is what makes a patterned background workable.
5. **Measure.** Each outline is projected onto the plane, and the smallest enclosing
   rectangle gives the length and width.

## Distance

A pinhole camera sees a square of side `W` at distance `D` as `w = f * W / D` pixels,
where `f` is the focal length in pixels.

- **Calibration** starts from `f = w * D / W` and refines it with the pose solver, which
  corrects for a slightly tilted marker.
- **Measurement** solves the marker's 3D pose from its four corners and reports the depth
  of its center along the optical axis. A rotated marker is therefore not mistaken for a
  distant one.

The focal length is stored with the frame size in `~/.retail-measure/calibration.json`.
It is rescaled for resized or rotated frames of the same aspect ratio. Other aspect
ratios are rejected, because they mean the sensor was cropped differently.

## The desktop app

For live video, readings are the median of the last nine frames in which the item stayed
in place. **Ready** appears once at least five of them agree within 3%.

One thread reads the camera and keeps only the newest frame, a worker thread measures it,
and the UI thread only draws. A slow stream or frame cannot freeze the window, and old
frames never queue up.
