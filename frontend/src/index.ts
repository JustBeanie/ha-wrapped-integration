// One bundle for the sidebar panel and the dashboard card. Home Assistant may load it twice
// (as the panel module and as an extra module on dashboards), so every define is guarded.
// The card editor and the share and video dialogs load on first use (see dialogs.ts).

import { WrappedCard } from "./card.js";
import { WrappedPanel } from "./panel.js";
import { WrappedTile } from "./tile.js";
import { WrappedStory } from "./story.js";
import { WrappedStoryControls } from "./story-controls.js";
import { WrappedJobControls } from "./job-controls.js";

const define = (name: string, element: CustomElementConstructor): void => {
  if (!customElements.get(name)) customElements.define(name, element);
};

define("ha-wrapped-tile", WrappedTile);
define("ha-wrapped-panel", WrappedPanel);
define("ha-wrapped-card", WrappedCard);
define("ha-wrapped-story", WrappedStory);
define("ha-wrapped-story-controls", WrappedStoryControls);
define("ha-wrapped-job-controls", WrappedJobControls);

window.customCards ??= [];
if (!window.customCards.some((card) => card.type === "ha-wrapped-card")) {
  window.customCards.push({
    type: "ha-wrapped-card",
    name: "HA Wrapped",
    description: "Your Wrapped recap, with a link to the full story.",
    preview: false,
  });
}
