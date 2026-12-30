import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

// Mantine reads these browser APIs, jsdom has none of them.
window.matchMedia ??= ((query: string) => ({
  matches: false,
  media: query,
  onchange: null,
  addEventListener: () => undefined,
  removeEventListener: () => undefined,
  addListener: () => undefined,
  removeListener: () => undefined,
  dispatchEvent: () => false,
})) as typeof window.matchMedia;

class ResizeObserverStub {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
}
globalThis.ResizeObserver ??= ResizeObserverStub;

window.HTMLElement.prototype.scrollIntoView ??= () => undefined;

// An autosizing textarea listens for fonts to load; jsdom has no `document.fonts`.
if (!("fonts" in document)) {
  Object.defineProperty(document, "fonts", {
    value: { addEventListener: () => undefined, removeEventListener: () => undefined },
  });
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  window.sessionStorage.clear();
});

// The player library drives custom elements with media APIs jsdom does not have. Its parts become plain boxes: the tests
// check what this app puts into the player, the controls themselves are the browser test's.
vi.mock("media-chrome/react", async () => {
  const { createElement } = await import("react");
  const box = ({ children }: { children?: React.ReactNode }) => createElement("div", null, children);
  const names = [
    "MediaControlBar", "MediaController", "MediaFullscreenButton", "MediaMuteButton", "MediaPlayButton", "MediaPlaybackRateButton",
    "MediaSeekBackwardButton", "MediaSeekForwardButton", "MediaTimeDisplay", "MediaTimeRange",
  ];
  return Object.fromEntries(names.map((name) => [name, box]));
});
