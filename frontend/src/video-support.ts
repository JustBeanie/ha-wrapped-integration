// Feature detection for video export, kept apart so the story can show "Export video"
// without loading the recorder and its dialog.

/**
 * WebM first: Chrome, Edge and Firefox record it natively, while some Chromium builds claim
 * MP4 but write nothing. Safari only records MP4, so it gets MP4.
 */
const TYPES = [
  "video/webm;codecs=vp9",
  "video/webm;codecs=vp8",
  "video/webm",
  "video/mp4;codecs=avc1",
  "video/mp4",
];

/** The recording type this browser supports, or undefined when it can't record a canvas. */
export function videoType(): string | undefined {
  if (
    typeof MediaRecorder === "undefined" ||
    typeof HTMLCanvasElement.prototype.captureStream !== "function"
  )
    return undefined;
  return TYPES.find((type) => MediaRecorder.isTypeSupported(type));
}

/** Whether this browser can record a video at all. */
export const videoSupported = (): boolean => videoType() !== undefined;
