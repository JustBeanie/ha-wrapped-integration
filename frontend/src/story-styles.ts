import { css } from "lit";
import { brand } from "./styles.js";

/** Styles for the story element: stage, colour worlds, visuals and motion. */
export const storyStyles = [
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
    .stale {
      color: var(--error-color, #b00020);
      font-size: 16px;
      line-height: 1.5;
      margin: 12px 0 0;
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
    .share-now {
      font: inherit;
      font-weight: 800;
      min-height: 44px;
      padding: 10px 26px;
      margin-top: 24px;
      align-self: flex-start;
      border: 0;
      border-radius: 999px;
      cursor: pointer;
      background: var(--fg);
      color: var(--bg);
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
    .still .ring {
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

/** Styles for the story's playback controls and "More options" menu. */
export const controlsStyles = css`
  :host {
    display: contents;
  }
  * {
    box-sizing: border-box;
  }
  ::selection {
    background: var(--wrapped-gold);
    color: var(--wrapped-ink);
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
  @keyframes rise {
    from {
      opacity: 0;
      transform: translateY(18px);
    }
  }

  /* Still mode: the menu opens without rising. */
  :host([still]) .menu {
    animation: none !important;
    transition: none !important;
  }
  @media (prefers-reduced-motion: reduce) {
    * {
      animation: none !important;
      transition: none !important;
      scroll-behavior: auto;
    }
  }  /* High contrast: keep focus rings visible in system colors. */
  @media (forced-colors: active) {
    button:focus-visible,
    input:focus-visible {
      outline-color: Highlight;
    }
  }
`;
