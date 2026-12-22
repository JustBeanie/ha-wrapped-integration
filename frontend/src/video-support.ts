// Feature detection for video export, kept apart so the story can show "Export video"
// without loading the recorder and its dialog.

const WEBM = ["video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"];
const MP4 = ["video/mp4;codecs=avc1", "video/mp4"];

/**
 * Safari and every iOS browser or app web view. The vendor is checked because app web views
 * leave "Safari" out of their user agent, and Chromium's says "Safari" too.
 */
const webkit = (): boolean =>
  navigator.vendor.startsWith("Apple");

/** The recording type this browser supports, or undefined when it can't record a canvas. */
export function videoType(): string | undefined {
  if (
    typeof MediaRecorder === "undefined" ||
    typeof HTMLCanvasElement.prototype.captureStream !== "function"
  )
    return undefined;
  // WebM first: Chrome, Edge and Firefox record it natively, while some Chromium builds claim
  // MP4 but write nothing. Safari records both since 18.4, but Apple's apps play and share MP4.
  const types = webkit() ? [...MP4, ...WEBM] : [...WEBM, ...MP4];
  return types.find((type) => MediaRecorder.isTypeSupported(type));
}

/** Whether this browser can record a video at all. */
export const videoSupported = (): boolean => videoType() !== undefined;
