import {
  LitElement,
  css,
  html,
  nothing,
  svg,
  type PropertyValues,
  type TemplateResult,
} from "lit";
import { keyed } from "lit/directives/keyed.js";
import { brand } from "./styles.js";
import { displayUnit, displayValue, visual } from "./visuals.js";
import type { SaveToMedia, StoryCard } from "./types.js";
import {
  archetypeKicker,
  confettiColors,
  introYear,
  worldName,
  worldOf,
} from "./worlds.js";
import { styleMap } from "lit/directives/style-map.js";
import type { WrappedShare } from "./share-dialog.js";
import type { WrappedVideo } from "./video-dialog.js";
import { videoSupported } from "./video-support.js";
import { loadShareDialog, loadVideoDialog } from "./dialogs.js";

const ADVANCE_MS = 6000;
/** How long the personality card holds its blurred teaser before the reveal. */
const TEASE_MS = 1300;
/** The closing confetti burst: one shot, then the pieces are removed. */
const BURST_MS = 1500;
/** Fixed spread for the burst pieces, so every run looks the same and stays cheap. */
const CONFETTI = Array.from({ length: 28 }, (_, i) => {
  const angle = (i / 28) * Math.PI * 2 + (i % 3) * 0.35;
  const reach = 150 + ((i * 47) % 130);
  return {
    x: Math.round(Math.cos(angle) * reach * 1.4),
    y: Math.round(Math.sin(angle) * reach + 70),
    r: ((i * 137) % 540) - 270,
    w: 6 + (i % 3) * 3,
    h: i % 4 === 0 ? 6 + (i % 3) * 3 : 14,
    round: i % 4 === 0,
    delay: (i % 5) * 30,
  };
});
const READ_ALOUD_KEY = "ha-wrapped-read-aloud";

/** The browser's own speech engine; nothing leaves the device and no HA service is called. */
const speech = (): SpeechSynthesis | undefined =>
  typeof speechSynthesis !== "undefined" &&
  typeof SpeechSynthesisUtterance !== "undefined"
    ? speechSynthesis
    : undefined;

const storedReadAloud = (): boolean => {
  try {
    return localStorage.getItem(READ_ALOUD_KEY) === "1";
  } catch {
    return false;
  }
};
const COUNT_MS = 900;

const icon = (path: string): TemplateResult =>
  html`${svg`<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d=${path} fill="currentColor"/></svg>`}`;
const ICONS = {
  previous: "M15.4 5.4 14 4l-8 8 8 8 1.4-1.4L8.8 12z",
  next: "M8.6 18.6 10 20l8-8-8-8-1.4 1.4 6.6 6.6z",
  play: "M8 5v14l11-7z",
  pause: "M7 5h4v14H7zm6 0h4v14h-4z",
  more: "M6 10.5a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zm6 0a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zm6 0a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3z",
};

/** A slider from zero to roughly three times the real value, on a round scale. */
export function guessRange(value: number): {
  max: number;
  step: number;
  start: number;
} {
  const target = Math.max(value * 3, 1);
  const power = 10 ** Math.floor(Math.log10(target));
  const max =
    ([1, 2, 2.5, 5, 10].find((f) => f * power >= target) ?? 10) * power;
  const step = max >= 100 ? max / 100 : max / 50;
  return { max, step, start: Math.round(max / 2 / step) * step };
}
const number = (value: number, language: string, step: number): string =>
  new Intl.NumberFormat(language, {
    maximumFractionDigits: step < 1 ? 1 : 0,
  }).format(value);

/** One focusable story shared by the panel and inline dashboard card. */
export class WrappedStory extends LitElement {
  static override properties = {
    cards: { attribute: false },
    language: { type: String },
    reducedMotion: { type: Boolean },
    suspended: { type: Boolean },
    controls: { type: String },
    autoplay: { type: Boolean },
    saveMedia: { attribute: false },
    start: { attribute: false },
    _index: { state: true },
    _teasing: { state: true },
    _burst: { state: true },
    _playing: { state: true },
    _systemReduced: { state: true },
    _menu: { state: true },
    _away: { state: true },
    _guess: { state: true },
    _guessed: { state: true },
    _reading: { state: true },
  };
  static override styles = [
    brand,
    css`
      :host {
        display: block;
        color: var(--wrapped-cream);
        font-family: var(
          --paper-font-body1_-_font-family,
          "Segoe UI",
          sans-serif
        );
        --ease-out: cubic-bezier(0.16, 1, 0.3, 1);
      }
      * {
        box-sizing: border-box;
      }
      .no-cards {
        color: var(--primary-text-color, var(--wrapped-ink));
        font-size: 16px;
        line-height: 1.5;
      }
      ::selection {
        background: var(--wrapped-gold);
        color: var(--wrapped-ink);
      }
      .stage {
        position: relative;
        /* An entering slide starts offset and tilted; it must never widen the page. */
        overflow-x: clip;
        overflow-clip-margin: 6px;
      }

      /* Colour worlds. */
      .surface {
        background: var(--bg);
        color: var(--fg);
        border-radius: 28px;
        padding: clamp(24px, 5vw, 56px);
        /* One steady height for most cards, so the buttons below don't jump around. */
        min-height: clamp(460px, 64vh, 640px);
        display: flex;
        flex-direction: column;
        justify-content: center;
        position: relative;
        isolation: isolate;
        overflow: hidden;
        touch-action: pan-y;
        overflow-wrap: anywhere;
      }
      .glow {
        position: absolute;
        z-index: -1;
        width: 70%;
        aspect-ratio: 1;
        border-radius: 50%;
        filter: blur(56px);
        opacity: 0.45;
        pointer-events: none;
      }
      .glow.a {
        background: var(--glow-a);
        top: -30%;
        right: -20%;
        animation: drift-a 16s ease-in-out infinite alternate;
      }
      .glow.b {
        background: var(--glow-b);
        bottom: -35%;
        left: -25%;
        animation: drift-b 19s ease-in-out infinite alternate;
      }
      .ring {
        position: absolute;
        z-index: -1;
        width: 58%;
        aspect-ratio: 1;
        border: clamp(18px, 4vw, 40px) solid var(--ring);
        border-radius: 50%;
        right: -18%;
        bottom: -26%;
        pointer-events: none;
        animation: spin 40s linear infinite;
        border-left-color: transparent;
      }
      .surface.odd .ring {
        right: auto;
        left: -22%;
        top: -30%;
        bottom: auto;
      }
      .giant {
        position: absolute;
        z-index: -1;
        right: -0.06em;
        bottom: -0.2em;
        font-size: clamp(140px, 30vw, 300px);
        font-weight: 900;
        line-height: 1;
        letter-spacing: -0.06em;
        color: transparent;
        -webkit-text-stroke: 2px var(--ring);
        pointer-events: none;
        user-select: none;
      }

      /* Entrances: the whole card slides in, then its parts rise in turn. */
      .surface.enter {
        animation: enter-next 560ms var(--ease-out) both;
      }
      .surface.enter.back {
        animation-name: enter-back;
      }
      .surface.enter > :not(.glow, .ring, .giant, .confetti, .tease) {
        animation: rise 620ms var(--ease-out) both;
      }
      .surface.enter > h2 {
        animation-delay: 90ms;
      }
      .surface.enter > :nth-child(n + 6) {
        animation-delay: 180ms;
      }
      .surface.enter > .fun,
      .surface.enter > .traits {
        animation-delay: 300ms;
      }
      .surface.enter > .metric {
        animation: pop 700ms var(--ease-out) 160ms both;
      }

      /* Personality teaser: the card waits, blurred, under a short kicker. */
      .surface > :not(.glow, .ring, .giant, .confetti, .tease) {
        transition:
          filter 450ms var(--ease-out),
          opacity 450ms var(--ease-out);
      }
      .surface.teasing > :not(.glow, .ring, .giant, .confetti, .tease) {
        filter: blur(18px);
        opacity: 0.45;
      }
      .tease {
        position: absolute;
        inset: 0;
        display: grid;
        place-items: center;
        margin: 0;
        padding: inherit;
        text-align: center;
        font-size: clamp(24px, 4vw, 40px);
        font-weight: 800;
        letter-spacing: -0.01em;
        pointer-events: none;
        animation: tease-in 400ms var(--ease-out) both;
      }
      /* Closing burst on the summary: flat brand colours, no layout of its own. */
      .confetti {
        position: absolute;
        inset: 0;
        z-index: 2;
        overflow: hidden;
        pointer-events: none;
      }
      .confetti i {
        position: absolute;
        left: 50%;
        top: 40%;
        width: var(--w);
        height: var(--h);
        border-radius: 2px;
        background: var(--c);
        opacity: 0;
        animation: burst 1300ms cubic-bezier(0.15, 0.75, 0.3, 1) var(--delay)
          both;
      }
      .confetti i.round {
        border-radius: 50%;
      }

      .kicker {
        font-size: 13px;
        font-weight: 800;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        margin: 0 0 14px;
        opacity: 0.85;
      }
      h2 {
        font-size: clamp(28px, 4.4vw, 54px);
        line-height: 1.08;
        font-weight: 900;
        letter-spacing: -0.02em;
        margin: 0 0 22px;
        max-width: 17ch;
        text-wrap: balance;
      }
      .surface.opening h2,
      .surface.archetype h2 {
        font-size: clamp(40px, 8vw, 88px);
        max-width: 12ch;
      }
      .metric {
        font-size: clamp(56px, 11vw, 120px);
        line-height: 1;
        font-weight: 900;
        letter-spacing: -0.04em;
        margin: 4px 0 18px;
        font-variant-numeric: tabular-nums;
      }
      .metric .unit {
        /* The unit inherits a 56px minimum metric size: .3em is at least 16.8px. */
        --slop-allow: tiny-body-text;
        font-size: 0.3em;
        font-weight: 700;
        letter-spacing: 0;
      }
      .chart-total {
        font-size: 40px;
        font-weight: 900;
        margin: 0;
        font-variant-numeric: tabular-nums;
      }
      .copy,
      .detail {
        font-size: 17px;
        line-height: 1.5;
        margin: 8px 0 0;
        max-width: 52ch;
      }
      .fun {
        font-size: clamp(18px, 2.4vw, 24px);
        line-height: 1.35;
        font-weight: 700;
        margin: 6px 0 0;
        max-width: 30ch;
        text-wrap: pretty;
      }
      .traits {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        list-style: none;
        padding: 0;
        margin: 22px 0 0;
      }
      .achievements {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        list-style: none;
        padding: 0;
        margin: 14px 0 0;
      }
      .achievements li {
        border: 2px solid currentColor;
        border-radius: 999px;
        padding: 4px 10px;
        font-size: 13px;
        font-weight: 800;
      }
      .achievements li::before {
        content: "★ ";
      }
      .traits li {
        border: 2px solid currentColor;
        border-radius: 999px;
        padding: 6px 14px;
        font-size: 15px;
        font-weight: 800;
      }
      /* Guess the number: a slider stands in for the headline until revealed. */
      .guess {
        margin: 4px 0 18px;
        max-width: 30rem;
      }
      .guess label {
        display: block;
        font-size: 17px;
        font-weight: 700;
        margin-bottom: 10px;
      }
      .guess .guess-value {
        margin: 0;
        font-size: clamp(36px, 7vw, 64px);
        font-weight: 900;
        letter-spacing: -0.03em;
        line-height: 1.1;
        font-variant-numeric: tabular-nums;
      }
      .guess input[type="range"] {
        width: 100%;
        height: 44px;
        margin: 6px 0;
        accent-color: currentColor;
      }
      .guess .actions {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        margin-top: 8px;
      }
      .guess button {
        font: inherit;
        font-weight: 800;
        min-height: 44px;
        padding: 10px 22px;
        border-radius: 999px;
        cursor: pointer;
        border: 2px solid currentColor;
        background: transparent;
        color: inherit;
      }
      .guess button.reveal {
        background: var(--fg);
        color: var(--bg);
        border-color: var(--fg);
      }
      .guess-result {
        font-size: 17px;
        font-weight: 700;
        line-height: 1.45;
        margin: 0 0 6px;
      }
      .coverage {
        margin-top: 28px;
        font-size: 13px;
        line-height: 1.5;
        max-width: 65ch;
        opacity: 0.8;
      }

      /* Story-style progress: one segment per card. */
      .position {
        display: flex;
        gap: 12px;
        align-items: center;
        margin: 0 0 12px;
        font-size: 13px;
        font-weight: 700;
        color: var(--primary-text-color, #14213d);
      }
      .position > span {
        flex: 0 0 auto;
        white-space: nowrap;
        font-variant-numeric: tabular-nums;
      }
      .sr-only {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip-path: inset(50%);
        white-space: nowrap;
      }
      .segments {
        flex: 1;
        display: flex;
        gap: 4px;
      }
      .segments i {
        flex: 1;
        height: 5px;
        border-radius: 3px;
        background: var(--divider-color, #c8cad0);
        overflow: hidden;
      }
      .segments i::after {
        content: "";
        display: block;
        height: 100%;
        width: 0;
        background: var(--wrapped-knot);
      }
      .segments i.done::after {
        width: 100%;
      }
      .segments i.run::after {
        animation: fill var(--advance) linear both;
      }
      .segments.away i.run::after {
        animation-play-state: paused;
      }

      /* Playback controls: previous, play, next, and a menu for the rest. */
      .controls {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 10px;
        margin-top: 14px;
        position: relative;
        color: var(--primary-text-color, #14213d);
      }
      .controls button {
        width: 48px;
        height: 48px;
        border-radius: 50%;
        border: 0;
        padding: 0;
        display: grid;
        place-items: center;
        cursor: pointer;
        color: inherit;
        /* A tint of the theme's own text colour reads in light and dark themes alike. */
        background: color-mix(in srgb, currentColor 12%, transparent);
        transition: transform 160ms var(--ease-out);
      }
      .controls button.play {
        width: 56px;
        height: 56px;
        background: var(--wrapped-knot);
        color: #fff;
      }
      .controls button:hover:not(:disabled) {
        transform: scale(1.06);
      }
      .controls button:active:not(:disabled) {
        transform: scale(0.94);
      }
      .controls svg {
        width: 26px;
        height: 26px;
      }
      .controls .more {
        position: absolute;
        right: 0;
        background: transparent;
      }
      button:disabled {
        opacity: 0.4;
        cursor: default;
      }
      button:focus-visible,
      summary:focus-visible,
      input:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      .menu {
        position: absolute;
        right: 0;
        bottom: calc(100% + 8px);
        z-index: 2;
        min-width: 240px;
        white-space: nowrap;
        display: flex;
        flex-direction: column;
        gap: 4px;
        padding: 8px;
        border-radius: 16px;
        background: var(--card-background-color, #fff);
        color: var(--primary-text-color, #14213d);
        box-shadow: 0 8px 24px rgb(0 0 0 / 0.18);
        animation: rise 180ms var(--ease-out) both;
      }
      .menu[hidden] {
        display: none;
      }
      .menu > button,
      ::slotted(button) {
        font: inherit;
        text-align: left;
        border: 0;
        border-radius: 10px;
        padding: 10px 12px;
        min-height: 44px;
        background: transparent;
        color: inherit;
        cursor: pointer;
      }
      .menu > button:hover {
        background: var(--secondary-background-color, #eef0f3);
      }
      .menu label,
      ::slotted(label) {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 10px 12px;
        min-height: 44px;
        font-size: 15px;
      }
      input {
        accent-color: var(--wrapped-knot);
        width: 18px;
        height: 18px;
      }

      /* Visuals. */
      .comparison {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 24px;
      }
      .comparison span {
        display: block;
        margin-bottom: 8px;
        font-size: 15px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.08em;
      }
      .comparison strong {
        font-size: clamp(30px, 6vw, 60px);
        font-weight: 900;
        font-variant-numeric: tabular-nums;
      }
      .ranking {
        padding: 0;
        margin: 0;
        list-style: none;
        counter-reset: rank;
      }
      .ranking li {
        counter-increment: rank;
        padding: 12px 0;
        display: flex;
        gap: 14px;
        align-items: baseline;
        border-bottom: 1px solid
          color-mix(in srgb, currentColor 30%, transparent);
        line-height: 1.4;
        font-size: 17px;
      }
      .ranking li::before {
        content: counter(rank);
        font-weight: 900;
        font-size: 22px;
        min-width: 1.4ch;
      }
      .ranking li:first-child {
        font-size: 22px;
        font-weight: 800;
      }
      .ranking li span {
        flex: 1;
      }
      .ranking strong {
        white-space: nowrap;
        font-variant-numeric: tabular-nums;
      }
      .surface.enter .ranking li {
        animation: rise 520ms var(--ease-out) both;
      }
      .surface.enter .ranking li:nth-child(2) {
        animation-delay: 220ms;
      }
      .surface.enter .ranking li:nth-child(3) {
        animation-delay: 290ms;
      }
      .surface.enter .ranking li:nth-child(4) {
        animation-delay: 360ms;
      }
      .surface.enter .ranking li:nth-child(5) {
        animation-delay: 430ms;
      }
      .summary {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
        gap: 10px;
      }
      .summary-item {
        font: inherit;
        background: color-mix(in srgb, currentColor 10%, transparent);
        color: inherit;
        border: 0;
        border-radius: 16px;
        padding: 14px 16px;
        text-align: left;
        cursor: pointer;
      }
      .summary-item:hover {
        background: color-mix(in srgb, currentColor 18%, transparent);
      }
      .summary-item span {
        display: block;
        font-size: 14px;
        line-height: 1.4;
      }
      .summary-item strong {
        display: block;
        font-size: 26px;
        font-weight: 900;
        margin-top: 6px;
      }
      .bars {
        height: 180px;
        display: flex;
        align-items: stretch;
        gap: 5px;
        margin: 18px 0;
      }
      .bar-column {
        flex: 1;
        min-width: 0;
        display: flex;
        flex-direction: column;
        justify-content: flex-end;
        text-align: center;
      }
      .bar {
        height: var(--height);
        background: currentColor;
        min-height: 1px;
        border-radius: 6px 6px 2px 2px;
        transform-origin: bottom;
      }
      .surface.enter .bar {
        animation: grow 720ms var(--ease-out) 200ms both;
      }
      .bar-column span {
        font-size: 11px;
        line-height: 1.4;
        padding-top: 7px;
        overflow: hidden;
      }
      .heat {
        height: 64px;
      }
      .heat .bar {
        height: 32px;
        opacity: var(--strength);
        border-radius: 4px;
      }
      .clock {
        max-width: 260px;
        margin: 0 auto;
      }
      svg {
        width: 100%;
        display: block;
      }
      svg text {
        fill: currentColor;
        font: 12px sans-serif;
      }
      .surface.enter .clock line {
        animation: rise 500ms var(--ease-out) both;
      }
      .archetype-mark {
        width: 72px;
        margin-bottom: 18px;
      }
      details {
        margin-top: 16px;
        font-size: 14px;
      }
      summary {
        cursor: pointer;
        padding: 8px 0;
      }
      table {
        width: 100%;
        border-collapse: collapse;
      }
      th,
      td {
        text-align: left;
        padding: 8px 0;
        border-bottom: 1px solid currentColor;
      }
      td {
        text-align: right;
      }

      @keyframes enter-next {
        from {
          opacity: 0;
          transform: translateX(10%) scale(0.94) rotate(1.5deg);
        }
      }
      @keyframes enter-back {
        from {
          opacity: 0;
          transform: translateX(-10%) scale(0.94) rotate(-1.5deg);
        }
      }
      @keyframes rise {
        from {
          opacity: 0;
          transform: translateY(18px);
        }
      }
      @keyframes pop {
        0% {
          opacity: 0;
          transform: scale(0.6);
        }
        60% {
          opacity: 1;
          transform: scale(1.06);
        }
      }
      @keyframes grow {
        from {
          transform: scaleY(0);
        }
      }
      @keyframes fill {
        to {
          width: 100%;
        }
      }
      @keyframes drift-a {
        to {
          transform: translate(-22%, 18%) scale(1.15);
        }
      }
      @keyframes drift-b {
        to {
          transform: translate(20%, -14%) scale(0.9);
        }
      }
      @keyframes tease-in {
        from {
          opacity: 0;
          transform: translateY(8px);
        }
      }
      @keyframes burst {
        0% {
          opacity: 1;
          transform: translate(-50%, -50%) scale(0.3);
        }
        75% {
          opacity: 1;
        }
        100% {
          opacity: 0;
          transform: translate(calc(-50% + var(--x)), calc(-50% + var(--y)))
            rotate(var(--r));
        }
      }
      @keyframes spin {
        to {
          transform: rotate(360deg);
        }
      }

      /* Still mode: no entrances, drifts, spins or count-ups. */
      .still .surface,
      .still .surface *,
      .still .glow,
      .still .ring,
      .still .menu {
        animation: none !important;
        transition: none !important;
      }
      @media (prefers-reduced-motion: reduce) {
        * {
          animation: none !important;
          transition: none !important;
          scroll-behavior: auto;
        }
      }
      /* High contrast: background-only shapes vanish, so outline them in system colors. */
      @media (forced-colors: active) {
        .confetti {
          display: none;
        }
        .segments i {
          height: 7px;
          border: 1px solid CanvasText;
          background: Canvas;
        }
        .segments i::after {
          forced-color-adjust: none;
          background: Highlight;
        }
        .bar {
          forced-color-adjust: none;
          background: CanvasText;
          border: 1px solid CanvasText;
        }
        .heat .bar {
          opacity: 1;
          background: color-mix(
            in srgb,
            CanvasText calc(var(--strength) * 100%),
            Canvas
          );
        }
        .summary-item {
          border: 2px solid ButtonText;
        }
        .summary-item:hover {
          border-color: Highlight;
        }
        .achievements li,
        .traits li {
          border-color: CanvasText;
        }
        .guess input[type="range"] {
          accent-color: Highlight;
        }
        button:focus-visible,
        summary:focus-visible,
        input:focus-visible {
          outline-color: Highlight;
        }
      }
      @media (max-width: 480px) {
        .surface {
          min-height: 420px;
          border-radius: 20px;
        }
        .summary {
          grid-template-columns: 1fr 1fr;
        }
      }
    `,
  ];
  cards: StoryCard[] = [];
  language = "en";
  reducedMotion = false;
  suspended = false;
  controls: "playback" | "none" = "playback";
  autoplay = false;
  /** Offered in the share dialog when the recap can be saved to the Media panel. */
  saveMedia: SaveToMedia | undefined;
  /** The id of the card to open at, from a `#card=<id>` link; unknown ids open at card 1. */
  start: string | undefined;
  private _index = 0;
  private _playing = false;
  private _systemReduced = false;
  private _menu = false;
  /** The one card per story that asks for a guess, and where that stands. */
  private _guess: "pending" | "revealed" | "skipped" = "pending";
  private _guessed = 0;
  private _guessResume = false;
  /** Read aloud: off by default, remembered on this device. */
  private _reading = storedReadAloud();
  private _spoken = "";
  private _utterance: SpeechSynthesisUtterance | undefined;
  /** Auto-advance that came due while a card was still being read. */
  private _afterSpeech: (() => void) | undefined;
  private _direction = 1;
  private _shown = -1;
  /** The card whose entrance effects (teaser, burst) were last set up. */
  private _staged = -1;
  private _teasing = false;
  private _burst = false;
  private _teaseTimer: ReturnType<typeof setTimeout> | undefined;
  private _burstTimer: ReturnType<typeof setTimeout> | undefined;
  private _timer: ReturnType<typeof setTimeout> | undefined;
  private _hold: ReturnType<typeof setTimeout> | undefined;
  private _count = 0;
  private _held = false;
  private _resume = false;
  private _down: { x: number; y: number } | undefined;
  /** Out of sight: the tab is hidden or the card is scrolled off screen. */
  private _away = false;
  private _offscreen = false;
  /** Bumped on each return to sight, so the progress segment restarts with the timer. */
  private _sighted = 0;
  private _observer: IntersectionObserver | undefined;
  private _sight = (): void => {
    const away = document.hidden || this._offscreen;
    if (away === this._away) return;
    if (!away) this._sighted += 1;
    this._away = away;
  };
  private _media: MediaQueryList | undefined;
  private _motionChanged = (event: MediaQueryListEvent): void => {
    this._systemReduced = event.matches;
  };
  private _outside = (event: PointerEvent): void => {
    if (this._menu && !event.composedPath().includes(this)) this._menu = false;
  };
  private get _still(): boolean {
    return this.reducedMotion || this._systemReduced;
  }
  override connectedCallback(): void {
    super.connectedCallback();
    this.setAttribute("tabindex", "0");
    this.setAttribute("role", "region");
    this.setAttribute("aria-label", "Wrapped story");
    this.addEventListener("keydown", this._key);
    document.addEventListener("pointerdown", this._outside);
    this._media = matchMedia("(prefers-reduced-motion: reduce)");
    this._systemReduced = this._media.matches;
    this._media.addEventListener("change", this._motionChanged);
    document.addEventListener("visibilitychange", this._visibility);
    document.addEventListener("visibilitychange", this._sight);
    if (typeof IntersectionObserver === "function") {
      this._observer = new IntersectionObserver((entries) => {
        const entry = entries[entries.length - 1];
        if (!entry) return;
        this._offscreen = !entry.isIntersecting;
        this._sight();
      });
      this._observer.observe(this);
    }
    this._sight();
  }
  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this.removeEventListener("keydown", this._key);
    document.removeEventListener("pointerdown", this._outside);
    this._media?.removeEventListener("change", this._motionChanged);
    document.removeEventListener("visibilitychange", this._visibility);
    this._afterSpeech = undefined;
    this._silence();
    document.removeEventListener("visibilitychange", this._sight);
    this._observer?.disconnect();
    this._observer = undefined;
    this._offscreen = false;
    clearTimeout(this._timer);
    clearTimeout(this._hold);
    cancelAnimationFrame(this._count);
    this._playing = false;
    this._stopEffects();
  }
  protected override willUpdate(changed: PropertyValues<this>): void {
    if (changed.has("cards")) {
      this._index = this._startIndex();
      this._playing = this.autoplay;
      this._shown = -1;
      this._guess = "pending";
      this._guessResume = false;
      const card = this._guessCard();
      if (card) this._guessed = guessRange(card.fact?.value ?? 0).start;
    } else {
      if (changed.has("autoplay")) this._playing = this.autoplay;
      if (changed.has("start") && this.start !== undefined)
        this._go(this._startIndex());
    }
    if (changed.has("cards")) this._staged = -1;
    if (this._still) this._stopEffects();
    else if (this._staged !== this._index && this.isConnected) {
      this._staged = this._index;
      this._startEffects();
    }
  }
  /**
   * Entrance effects for the card just shown: a blurred teaser before the personality
   * reveal and a one-shot burst on the closing summary. Both are motion only, so Reduced
   * motion skips them; the teaser also runs in autoplay, since it ends by itself and only
   * holds the advance timer for its own length.
   */
  private _startEffects(): void {
    this._stopEffects();
    const card = this.cards[this._index];
    if (!card) return;
    if (card.visual === "archetype") {
      this._teasing = true;
      this._teaseTimer = setTimeout(() => {
        this._teasing = false;
      }, TEASE_MS);
    }
    if (
      this._index === this._lastSummary() &&
      !document.hidden &&
      !matchMedia("(forced-colors: active)").matches
    ) {
      this._burst = true;
      this._burstTimer = setTimeout(() => {
        this._burst = false;
      }, BURST_MS);
    }
  }
  private _stopEffects(): void {
    clearTimeout(this._teaseTimer);
    clearTimeout(this._burstTimer);
    this._teasing = false;
    this._burst = false;
  }
  private _lastSummary(): number {
    for (let i = this.cards.length - 1; i >= 0; i -= 1)
      if (this.cards[i]?.visual === "summary_grid") return i;
    return -1;
  }
  /** Skip the teaser straight to the reveal; true when there was one to skip. */
  private _reveal(): boolean {
    if (!this._teasing) return false;
    clearTimeout(this._teaseTimer);
    this._teasing = false;
    return true;
  }
  private _startIndex(): number {
    return Math.max(
      0,
      this.cards.findIndex((card) => card.id === this.start),
    );
  }
  private _visibility = (): void => {
    if (document.hidden) this._silence();
  };
  /** Read aloud is offered only with playback controls and a speech engine. */
  private get _canRead(): boolean {
    return !!speech() && this.controls !== "none" && !this.autoplay;
  }
  /** The words the current card shows, as they are shown; hidden guesses stay hidden. */
  private _speechText(card: StoryCard): string {
    const parts = [card.headline];
    if (card.fact && !this._guessing(card))
      parts.push(`${displayValue(card, this.language)} ${displayUnit(card)}`);
    if (card.fun && !card.narrated) parts.push(card.fun);
    if (card.subline && (!card.fact || card.narrated)) parts.push(card.subline);
    return parts
      .map((part) => part.trim())
      .filter(Boolean)
      .map((part) => (/[.!?…:]$/.test(part) ? part : `${part}.`))
      .join(" ");
  }
  /** Stop reading; an advance that was waiting on the speech goes ahead. */
  private _silence(): void {
    this._spoken = "";
    this._utterance = undefined;
    const pending = this._afterSpeech;
    this._afterSpeech = undefined;
    const synth = speech();
    if (synth && (synth.speaking || synth.pending || synth.paused))
      synth.cancel();
    pending?.();
  }
  /** Speak the current card when it (or what it shows) changes; stop when reading ends. */
  private _narrate(): void {
    const card = this.cards[this._index];
    const on =
      this._reading &&
      this._canRead &&
      !this.suspended &&
      this.isConnected &&
      !document.hidden &&
      !this._teasing &&
      card !== undefined;
    const key = on
      ? `${String(this._index)}:${String(this._guessing(card))}`
      : "";
    if (key === this._spoken) return;
    // A new card cancels whatever was being read, including a held advance.
    this._afterSpeech = undefined;
    this._silence();
    const synth = speech();
    if (!key || !card || !synth) return;
    this._spoken = key;
    const utterance = new SpeechSynthesisUtterance(this._speechText(card));
    utterance.lang = this.language || document.documentElement.lang || "en";
    const done = (): void => {
      if (this._utterance !== utterance) return;
      this._utterance = undefined;
      const pending = this._afterSpeech;
      this._afterSpeech = undefined;
      pending?.();
    };
    utterance.onend = done;
    utterance.onerror = done;
    this._utterance = utterance;
    if (synth.paused) synth.resume();
    synth.speak(utterance);
  }
  /** Run an auto-advance now, or once the card has been read, whichever is later. */
  private _whenRead(action: () => void): void {
    if (this._utterance) this._afterSpeech = action;
    else action();
  }
  private _setReading(on: boolean): void {
    this._reading = on;
    try {
      localStorage.setItem(READ_ALOUD_KEY, on ? "1" : "0");
    } catch {
      // Storage may be unavailable (private mode); the choice lasts this visit.
    }
  }
  protected override updated(): void {
    clearTimeout(this._timer);
    this._afterSpeech = undefined;
    if (this._still || this.suspended || this._menu) this._playing = false;
    // Guessing takes as long as it takes: hold playback until it is answered.
    if (this._playing && this._guessing(this.cards[this._index])) {
      this._playing = false;
      this._guessResume = true;
    }
    // Out of sight the story holds its place and carries on when seen again.
    // The personality teaser holds the timer; the card gets its full time after the reveal.
    const running = this._playing && !this._away && !this._teasing;
    if (running && this._index < this.cards.length - 1)
      this._timer = setTimeout(() => {
        this._whenRead(() => {
          if (this._playing) this._advance(1);
        });
      }, ADVANCE_MS);
    else if (running && this.autoplay && this.cards.length > 1)
      // Autoplay loops: after the last card, start again from the top.
      this._timer = setTimeout(() => {
        this._direction = 1;
        this._index = 0;
      }, ADVANCE_MS);
    if (this._shown !== this._index) {
      this._shown = this._index;
      this._countUp();
    }
    this._narrate();
  }
  /** Count the headline number up from zero; the final text is always restored. */
  private _countUp(): void {
    cancelAnimationFrame(this._count);
    const card = this.cards[this._index];
    const target = card?.fact?.value;
    const holder = this.renderRoot.querySelector(".metric .value");
    const text = [...(holder?.childNodes ?? [])]
      .filter((node): node is Text => node instanceof Text)
      .find((node) => node.data.trim() !== "");
    if (
      this._still ||
      !text ||
      card?.display_value !== undefined ||
      typeof target !== "number" ||
      !Number.isFinite(target) ||
      Math.abs(target) < 2
    )
      return;
    const final = text.data;
    const digits = Number.isInteger(target) ? 0 : 1;
    const format = new Intl.NumberFormat(this.language, {
      maximumFractionDigits: digits,
      minimumFractionDigits: digits,
    });
    const compact = Math.abs(target) >= 10000;
    const started = performance.now();
    const step = (now: number): void => {
      const t = Math.min(1, (now - started) / COUNT_MS);
      if (t >= 1 || !text.isConnected || this._still) {
        text.data = final;
        return;
      }
      const eased = 1 - (1 - t) ** 3;
      text.data = compact
        ? new Intl.NumberFormat(this.language, {
            notation: "compact",
            maximumFractionDigits: 1,
          }).format(target * eased)
        : format.format(target * eased);
      this._count = requestAnimationFrame(step);
    };
    this._count = requestAnimationFrame(step);
  }
  /** The first card with a single plain headline number, in interactive story mode only. */
  private _guessCard(): StoryCard | undefined {
    if (this.autoplay || this.controls === "none") return undefined;
    return this.cards.find(
      (card) =>
        card.visual === "big_number" &&
        card.display_value === undefined &&
        typeof card.fact?.value === "number" &&
        Number.isFinite(card.fact.value) &&
        card.fact.value >= 2,
    );
  }
  private _guessing(card: StoryCard | undefined): boolean {
    return (
      card !== undefined &&
      this._guess === "pending" &&
      this._guessCard()?.id === card.id
    );
  }
  private _answer(how: "revealed" | "skipped"): void {
    this._guess = how;
    if (this._guessResume && !this._still) this._playing = true;
    this._guessResume = false;
    void this.updateComplete.then(() => {
      // The controls just went away; keep keyboard focus in the story.
      this.focus();
      this._countUp();
    });
  }
  private _guessPanel(card: StoryCard): TemplateResult {
    const range = guessRange(card.fact?.value ?? 0);
    const unit = displayUnit(card);
    const shown = `${number(this._guessed, this.language, range.step)} ${unit}`;
    return html`<div class="guess">
      <label for="guess">Guess the number first</label>
      <p class="guess-value" aria-hidden="true">${shown}</p>
      <input
        id="guess"
        type="range"
        min="0"
        max=${range.max}
        step=${range.step}
        .value=${String(this._guessed)}
        aria-valuetext=${shown}
        @input=${(e: Event) => {
          this._guessed = Number((e.target as HTMLInputElement).value);
        }}
        @keydown=${(e: KeyboardEvent) => {
          if (e.key === "Enter") {
            e.preventDefault();
            this._answer("revealed");
          }
        }}
      />
      <div class="actions">
        <button
          class="reveal"
          @click=${() => {
            this._answer("revealed");
          }}
        >
          Reveal
        </button>
        <button
          class="skip"
          @click=${() => {
            this._answer("skipped");
          }}
        >
          Skip
        </button>
      </div>
    </div>`;
  }
  private _guessResult(card: StoryCard): TemplateResult | typeof nothing {
    if (this._guess !== "revealed" || this._guessCard()?.id !== card.id)
      return nothing;
    const actual = card.fact?.value ?? 0;
    const step = guessRange(actual).step;
    const off = Math.abs(this._guessed - actual) / actual;
    const verdict =
      off <= 0.1
        ? "Spot on!"
        : off <= 0.3
          ? "So close!"
          : this._guessed > actual
            ? "Too high!"
            : "Too low!";
    const unit = displayUnit(card);
    return html`<p class="guess-result" role="status">
      ${verdict} You guessed ${number(this._guessed, this.language, step)}
      ${unit}. It was ${displayValue(card, this.language)} ${unit}.
    </p>`;
  }
  private _go(index: number): void {
    const next = Math.max(0, Math.min(this.cards.length - 1, index));
    if (next === this._index) return;
    this._direction = next > this._index ? 1 : -1;
    this._index = next;
    if (this._index === this.cards.length - 1 && !this.autoplay)
      this._playing = false;
  }
  private _advance(delta: number): void {
    this._go(this._index + delta);
  }
  private _key = (event: KeyboardEvent): void => {
    const path = event.composedPath();
    // Keys inside the open share dialog belong to the dialog, not the story.
    if (path.some((item) => item instanceof HTMLDialogElement)) return;
    if (event.key === "Escape" && this._menu) {
      event.preventDefault();
      this._closeMenu();
      return;
    }
    const origin = path[0];
    if (
      origin instanceof HTMLInputElement ||
      origin instanceof HTMLSelectElement ||
      event.altKey ||
      event.ctrlKey ||
      event.metaKey
    )
      return;
    if (event.key === "ArrowRight") {
      event.preventDefault();
      this._advance(1);
    }
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      this._advance(-1);
    }
    if (
      (event.key === " " || event.key === "Enter") &&
      !(origin instanceof HTMLButtonElement) &&
      this._reveal()
    ) {
      event.preventDefault();
      return;
    }
    if (event.key === " " && !(origin instanceof HTMLButtonElement)) {
      event.preventDefault();
      this._toggle();
    }
  };
  private _toggle(): void {
    if (this._still) return;
    if (this._index === this.cards.length - 1) {
      this._direction = -1;
      this._index = 0;
    }
    this._playing = !this._playing;
    // Narration follows the play control: pause with it, pick up where it left off.
    const synth = speech();
    if (!synth || !this._utterance) return;
    if (this._playing) synth.resume();
    else synth.pause();
  }
  private _openMenu(): void {
    this._menu = true;
    void this.updateComplete.then(() => {
      this.renderRoot
        .querySelector<HTMLElement>(".menu > button, .menu input")
        ?.focus();
    });
  }
  private _closeMenu(): void {
    this._menu = false;
    void this.updateComplete.then(() => {
      this.renderRoot.querySelector<HTMLButtonElement>("button.more")?.focus();
    });
  }
  private _pointerDown(event: PointerEvent): void {
    if (
      event
        .composedPath()
        .some(
          (item) =>
            item instanceof HTMLElement &&
            ["BUTTON", "SUMMARY", "INPUT"].includes(item.tagName),
        )
    )
      return;
    this._down = { x: event.clientX, y: event.clientY };
    this._held = false;
    this._resume = this._playing;
    this._hold = setTimeout(() => {
      this._held = true;
      this._playing = false;
    }, 250);
  }
  private _pointerUp(event: PointerEvent): void {
    clearTimeout(this._hold);
    if (!this._down) return;
    const dx = event.clientX - this._down.x,
      dy = event.clientY - this._down.y;
    this._down = undefined;
    if (this._held) {
      this._playing = this._resume;
      return;
    }
    if (Math.abs(dy) > Math.abs(dx) && Math.abs(dy) > 30) return;
    if (Math.abs(dx) > 40) {
      this._advance(dx < 0 ? 1 : -1);
      return;
    }
    // A tap during the personality teaser reveals the card instead of moving on.
    if (this._reveal()) return;
    const bounds =
      event.currentTarget instanceof HTMLElement
        ? event.currentTarget.getBoundingClientRect()
        : null;
    this._advance(
      bounds && event.clientX - bounds.left < bounds.width / 3 ? -1 : 1,
    );
  }

  private _surface(card: StoryCard): TemplateResult {
    const fraction = card.fact?.coverage.fraction;
    const kicker =
      card.visual === "archetype" ? archetypeKicker(this.cards) : "";
    const giant = introYear(card);
    const colors = worldOf(card);
    return html`<article
      style=${styleMap({
        "--bg": colors.background,
        "--fg": colors.text,
        "--glow-a": colors.glowA,
        "--glow-b": colors.glowB,
        "--ring": colors.ring,
      })}
      data-world=${worldName(card)}
      class="surface ${this._shown === -1 && this._index === 0
        ? ""
        : "enter"} ${this._direction < 0 ? "back" : ""} ${this._index % 2
        ? "odd"
        : ""} ${card.visual === "archetype"
        ? "archetype"
        : ""} ${card.visual === "intro" || card.visual === "outro"
        ? "opening"
        : ""} ${this._teasing ? "teasing" : ""}"
      @pointerdown=${(e: PointerEvent) => {
        this._pointerDown(e);
      }}
      @pointerup=${(e: PointerEvent) => {
        this._pointerUp(e);
      }}
      @pointercancel=${() => {
        clearTimeout(this._hold);
        this._down = undefined;
        this._playing = this._resume;
      }}
    >
      <div class="glow a" aria-hidden="true"></div>
      <div class="glow b" aria-hidden="true"></div>
      <div class="ring" aria-hidden="true"></div>
      ${giant
        ? html`<div class="giant" aria-hidden="true">${giant}</div>`
        : nothing}
      ${kicker ? html`<p class="kicker">${kicker}</p>` : nothing}
      <h2>${card.headline}</h2>
      ${this._guessing(card)
        ? this._guessPanel(card)
        : visual(card, this.cards, this.language, (id) => {
            this._go(this.cards.findIndex((item) => item.id === id));
          })}
      ${this._guessResult(card)}
      ${card.fun && !card.narrated
        ? html`<p class="fun">${card.fun}</p>`
        : nothing}
      ${card.subline && (!card.fact || card.narrated)
        ? html`<p class="copy">${card.subline}</p>`
        : nothing}
      ${card.traits?.length
        ? html`<ul class="traits" aria-label="Also">
            ${card.traits.map((trait) => html`<li>Also: ${trait}</li>`)}
          </ul>`
        : nothing}
      ${card.fact
        ? html`<footer class="coverage">
            ${fraction === null
              ? "Historical completeness unknown."
              : `${String(Math.round((fraction ?? 0) * 100))}% of period hours recorded.`}
            ${card.fact.coverage.note}
            ${typeof card.fact.details.method === "string"
              ? html`<br />${card.fact.details.method}`
              : nothing}
          </footer>`
        : nothing}
      ${this._teasing
        ? html`<p class="tease" aria-hidden="true">${kicker} is…</p>`
        : nothing}
      ${this._burst ? this._confetti(card) : nothing}
    </article>`;
  }
  private _confetti(card: StoryCard): TemplateResult {
    const colors = confettiColors(card);
    return html`<div class="confetti" aria-hidden="true">
      ${CONFETTI.map(
        (piece, i) =>
          html`<i
            class=${piece.round ? "round" : ""}
            style=${styleMap({
              "--x": `${String(piece.x)}px`,
              "--y": `${String(piece.y)}px`,
              "--r": `${String(piece.r)}deg`,
              "--w": `${String(piece.w)}px`,
              "--h": `${String(piece.h)}px`,
              "--c": colors[i % colors.length] ?? "currentColor",
              "--delay": `${String(piece.delay)}ms`,
            })}
          ></i>`,
      )}
    </div>`;
  }
  protected override render(): TemplateResult {
    const card = this.cards[this._index];
    if (!card)
      return html`<p class="no-cards">
        No story cards are available for this period.
      </p>`;
    const last = this.cards.length - 1;
    return html`<div class="stage ${this._still ? "still" : ""}">
      <div class="position">
        <div
          class="segments ${this._away ? "away" : ""}"
          role="img"
          aria-label=${`Card ${String(this._index + 1)} of ${String(this.cards.length)}`}
          style=${`--advance: ${String(ADVANCE_MS)}ms`}
        >
          ${this.cards.map((_, index) =>
            keyed(
              `${String(index)}-${String(index === this._index && this._playing && !this._teasing)}-${String(this._sighted)}`,
              html`<i
                class=${index < this._index
                  ? "done"
                  : index === this._index
                    ? this._teasing
                      ? ""
                      : this._playing
                        ? "run"
                        : "done"
                    : ""}
              ></i>`,
            ),
          )}
        </div>
        <span aria-live="polite"
          >${this._index + 1} / ${this.cards.length}<span class="sr-only"
            >: ${card.headline}</span
          ></span
        >
      </div>
      ${keyed(this._index, this._surface(card))}
      ${this.controls === "none" ? nothing : this._controls(card, last)}
      <ha-wrapped-video
        .cards=${this.cards}
        .save=${this.saveMedia}
        .reduced=${this._still}
        language=${this.language}
      ></ha-wrapped-video>
      <ha-wrapped-share
        .cards=${this.cards}
        .save=${this.saveMedia}
        language=${this.language}
      ></ha-wrapped-share>
    </div>`;
  }
  private _controls(card: StoryCard, last: number): TemplateResult {
    return html`<nav class="controls" aria-label="Story navigation">
      <button
        aria-label="Previous"
        title="Previous"
        @click=${() => {
          this._advance(-1);
        }}
        ?disabled=${this._index === 0}
      >
        ${icon(ICONS.previous)}
      </button>
      <button
        class="play"
        aria-label=${this._playing ? "Pause" : "Play story"}
        title=${this._playing ? "Pause" : "Play story"}
        @click=${() => {
          this._toggle();
        }}
        ?disabled=${this._still}
      >
        ${icon(this._playing ? ICONS.pause : ICONS.play)}
      </button>
      <button
        aria-label="Next"
        title="Next"
        @click=${() => {
          this._advance(1);
        }}
        ?disabled=${this._index >= last}
      >
        ${icon(ICONS.next)}
      </button>
      <button
        class="more"
        aria-label="More options"
        title="More options"
        aria-expanded=${this._menu ? "true" : "false"}
        @click=${() => {
          if (this._menu) this._closeMenu();
          else this._openMenu();
        }}
      >
        ${icon(ICONS.more)}
      </button>
      <div
        class="menu"
        role="group"
        aria-label="More options"
        ?hidden=${!this._menu}
      >
        <button
          @click=${async () => {
            this._playing = false;
            this._menu = false;
            // The dialog hands focus back to "More options", which stays visible.
            this.renderRoot
              .querySelector<HTMLButtonElement>("button.more")
              ?.focus();
            await loadShareDialog();
            const dialog =
              this.renderRoot.querySelector<WrappedShare>("ha-wrapped-share");
            await dialog?.open(card);
          }}
        >
          Share image
        </button>
        ${
          videoSupported()
            ? html`<button
                @click=${async () => {
                  this._playing = false;
                  this._menu = false;
                  this.renderRoot
                    .querySelector<HTMLButtonElement>("button.more")
                    ?.focus();
                  await loadVideoDialog();
                  await this.renderRoot
                    .querySelector<WrappedVideo>("ha-wrapped-video")
                    ?.open();
                }}
              >
                Export video
              </button>`
            : nothing
        }
        <label
          ><input
            type="checkbox"
            .checked=${this._still}
            ?disabled=${this._systemReduced}
            @change=${(e: Event) => {
              this.reducedMotion = (e.target as HTMLInputElement).checked;
            }}
          />Reduced motion</label
        >
        ${this._canRead
          ? html`<label
              ><input
                type="checkbox"
                .checked=${this._reading}
                @change=${(e: Event) => {
                  this._setReading((e.target as HTMLInputElement).checked);
                }}
              />Read aloud</label
            >`
          : nothing}
        <slot name="menu"></slot>
      </div>
    </nav>`;
  }
}
