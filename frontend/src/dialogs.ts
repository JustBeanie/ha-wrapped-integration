// The share and video dialogs are large and rarely opened, so each loads on first use.
// Vite emits them as chunks next to the bundle and imports them relative to its URL.
// Both reject when their chunk is gone, as on a page left open across an update.

const define = (name: string, element: CustomElementConstructor): void => {
  if (!customElements.get(name)) customElements.define(name, element);
};

export async function loadShareDialog(): Promise<void> {
  const { WrappedShare } = await import("./share-dialog.js");
  define("ha-wrapped-share", WrappedShare);
}

export async function loadVideoDialog(): Promise<void> {
  const { WrappedVideo } = await import("./video-dialog.js");
  define("ha-wrapped-video", WrappedVideo);
}
