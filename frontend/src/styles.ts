import { css } from "lit";

// Brand colours (brand/BRAND.md). Story surfaces use these; the frame follows the HA theme.
export const brand = css`
  :host {
    --wrapped-ink: #14213d;
    --wrapped-cream: #fff6e9;
    --wrapped-ribbon: #ff6b57;
    --wrapped-knot: #e2473a;
    --wrapped-gold: #ffb627;
  }
`;

export const tile = css`
  .tile {
    border-radius: 20px;
    padding: 20px 22px;
    display: flex;
    flex-direction: column;
    gap: 6px;
    min-height: 148px;
  }
  .tile.ink {
    background: var(--wrapped-ink);
    color: var(--wrapped-cream);
  }
  .tile.ribbon {
    background: var(--wrapped-ribbon);
    color: var(--wrapped-ink);
  }
  .kicker {
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    opacity: 0.8;
  }
  .big {
    font-size: 30px;
    font-weight: 800;
    line-height: 1.1;
  }
  .small {
    font-size: 15px;
    font-weight: 600;
    opacity: 0.9;
  }
  .actions {
    margin-top: auto;
    display: flex;
    align-items: center;
    gap: 12px;
  }
  button {
    font: inherit;
    font-weight: 700;
    font-size: 14px;
    border: 0;
    border-radius: 999px;
    padding: 8px 16px;
    cursor: pointer;
    background: var(--wrapped-cream);
    color: var(--wrapped-ink);
  }
  button:disabled {
    opacity: 0.6;
    cursor: progress;
  }
  button:focus-visible {
    outline: 3px solid var(--wrapped-gold);
    outline-offset: 2px;
  }
  @media (forced-colors: active) {
    button {
      border: 1px solid ButtonText;
    }
    button:focus-visible {
      outline-color: Highlight;
    }
  }
`;
