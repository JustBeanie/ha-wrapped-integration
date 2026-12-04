/**
 * The whole story as a short vertical video, recorded in the browser. Each frame draws the
 * card with the same renderer as the share PNG, on a 1080 × 1920 canvas, with the story's
 * entrance, count-up and bar growth. Nothing is uploaded unless the person saves it to Media.
 */
import { HEIGHT, WIDTH, drawCard, type ShareCopy } from "./share.js";

export const VIDEO_WIDTH = WIDTH;
export const VIDEO_HEIGHT = 1920;
export const SECONDS_PER_CARD = 3;
const FPS = 30;
const BITS_PER_SECOND = 1_500_000; // ~11 MB for 20 cards: under the 15 MiB Media cap.
const ENTER = 0.45;
const COUNT = 0.9;
const EXIT = 0.3;
const RISE = 80;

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

const clamp = (value: number): number => Math.min(1, Math.max(0, value));
const ease = (value: number): number => 1 - (1 - value) ** 3;

/**
 * Count a formatted number up from zero, keeping the language's separators and decimals:
 * "2,154" at 0.5 is "1,077". Text without a number is returned unchanged.
 */
export function countUp(
  value: string,
  progress: number,
  language: string,
): string {
  if (progress >= 1) return value;
  const parts = new Intl.NumberFormat(language).formatToParts(12345.6);
  const group = parts.find((part) => part.type === "group")?.value ?? ",";
  const decimal = parts.find((part) => part.type === "decimal")?.value ?? ".";
  const token = /\d(?:[\d\s\u00a0\u202f.,'\u2019]*\d)?/.exec(value);
  if (!token) return value;
  const raw = token[0];
  const grouped = raw.includes(group);
  const plain = raw.split(group).join("").replace(decimal, ".");
  const number = Number(plain);
  if (!Number.isFinite(number)) return value;
  const decimals = plain.includes(".") ? (plain.split(".")[1]?.length ?? 0) : 0;
  const counted = new Intl.NumberFormat(language, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
    useGrouping: grouped,
  }).format(number * clamp(progress));
  return (
    value.slice(0, token.index) +
    counted +
    value.slice(token.index + raw.length)
  );
}

/** Draw the frame at `time` seconds into the video. */
export function drawVideoFrame(
  ctx: CanvasRenderingContext2D,
  card: HTMLCanvasElement,
  copies: ShareCopy[],
  options: {
    footer: string;
    language: string;
    time: number;
    secondsPerCard: number;
    reduced: boolean;
  },
): void {
  const { footer, language, time, secondsPerCard, reduced } = options;
  const index = Math.min(copies.length - 1, Math.floor(time / secondsPerCard));
  const copy = copies[index];
  if (!copy) return;
  // Motion is timed in story seconds, so a shorter clip keeps the same shape.
  const local =
    ((time - index * secondsPerCard) / secondsPerCard) * SECONDS_PER_CARD;
  const enter = clamp(local / ENTER);
  const last = index === copies.length - 1;
  const exit = last ? 1 : clamp((SECONDS_PER_CARD - local) / EXIT);
  const counted = reduced ? 1 : ease(clamp(local / COUNT));
  drawCard(
    card,
    { ...copy, value: countUp(copy.value, counted, language) },
    footer,
    language,
    counted,
  );
  ctx.globalAlpha = 1;
  ctx.fillStyle = copy.world.background;
  ctx.fillRect(0, 0, VIDEO_WIDTH, VIDEO_HEIGHT);
  ctx.globalAlpha = Math.min(reduced ? enter : ease(enter), exit);
  const rise = reduced ? 0 : (1 - ease(enter)) * RISE;
  ctx.drawImage(card, 0, (VIDEO_HEIGHT - HEIGHT) / 2 + rise);
  ctx.globalAlpha = 1;
}

/** Record every card in real time; resolves with the finished clip. */
export async function recordVideo(
  copies: ShareCopy[],
  options: {
    footer: string;
    language: string;
    reduced: boolean;
    secondsPerCard?: number;
    onProgress?: (progress: number) => void;
    signal?: AbortSignal;
  },
): Promise<Blob> {
  const type = videoType();
  if (!type || !copies.length)
    throw new Error(
      "This browser can't record video. Try a recent Chrome, Edge or Safari.",
    );
  const secondsPerCard = options.secondsPerCard ?? SECONDS_PER_CARD;
  const canvas = document.createElement("canvas");
  canvas.width = VIDEO_WIDTH;
  canvas.height = VIDEO_HEIGHT;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("This browser can't draw the video.");
  const card = document.createElement("canvas");
  // Frames are pushed explicitly: an automatic capture rate only samples when the page
  // repaints, which a busy or background tab may not do, and the clip would come out short.
  const stream = canvas.captureStream(0);
  const [track] = stream.getVideoTracks();
  const frame = (time: number): void => {
    drawVideoFrame(ctx, card, copies, { ...options, time, secondsPerCard });
    (track as CanvasCaptureMediaStreamTrack | undefined)?.requestFrame();
  };
  frame(0);
  const recorder = new MediaRecorder(stream, {
    mimeType: type,
    videoBitsPerSecond: BITS_PER_SECOND,
  });
  const chunks: Blob[] = [];
  recorder.ondataavailable = (event) => {
    if (event.data.size) chunks.push(event.data);
  };
  const stopped = new Promise<void>((resolve) => {
    recorder.onstop = () => {
      resolve();
    };
  });
  const total = copies.length * secondsPerCard;
  // The encoder starts asynchronously; frames pushed before then are lost, so the clock
  // starts only once the recorder is running.
  const running = new Promise<void>((resolve) => {
    recorder.onstart = () => {
      resolve();
    };
  });
  recorder.start(1000);
  await running;
  const started = performance.now();
  try {
    await new Promise<void>((resolve, reject) => {
      const tick = (): void => {
        if (options.signal?.aborted) {
          reject(new DOMException("Recording cancelled", "AbortError"));
          return;
        }
        const time = Math.min(total, (performance.now() - started) / 1000);
        frame(time);
        options.onProgress?.(time / total);
        if (time >= total) resolve();
        else setTimeout(tick, 1000 / FPS);
      };
      tick();
    });
  } finally {
    recorder.stop();
    await stopped;
    for (const track of stream.getTracks()) track.stop();
  }
  const video = new Blob(chunks, { type: type.replace(/;.*$/, "") });
  if (!video.size)
    throw new Error(
      "The recording came out empty. Try again, or try another browser.",
    );
  return video;
}
