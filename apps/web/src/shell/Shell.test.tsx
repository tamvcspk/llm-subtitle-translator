import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { resetSession } from "../api/session";
import { progressRow, seriesPage } from "../test/fixtures";
import { serve, show } from "../test/render";

const healthy = {
  "/api/status": {
    body: {
      queue: { pending: 0, processing: 1, deferred: 0, done: 4, failed: 0 },
      daily_quota_pause: null,
      providers: [],
      settings: { key_warnings: [] },
    },
  },
  "/api/catalog/status": {
    body: { synced_at: Date.now() / 1000 - 30, attempted_at: null, status: "ok", warning: "", items: 3 },
  },
  "/api/auth/me": { body: { user: "admin", via: "session", can_change_password: true } },
  "/api/catalog": {
    body: {
      status: { synced_at: null, attempted_at: null, status: "", warning: "", items: 0 },
      languages: ["vi"],
      series: [],
      movies: { count: 0, missing: {}, failed: {}, ignored: {} },
    },
  },
  "/api/catalog/movies": { body: { status: {}, languages: ["vi"], items: [] } },
};

describe("Shell", () => {
  beforeEach(() => resetSession());
  afterEach(() => resetSession());

  it("offers Library, Activity and Settings, and no Suggestions while nothing was ever proposed", async () => {
    serve({ ...healthy, "/api/suggestions/summary": { body: { counts: { pending: 0, accepted: 0, rejected: 0 }, pending: 0, series: [] } } });
    show();
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(nav).toHaveTextContent("Library");
    expect(nav).toHaveTextContent("Activity");
    expect(nav).toHaveTextContent("Settings");
    await screen.findByRole("button", { name: "In progress" });
    expect(nav).not.toHaveTextContent("Suggestions");
  });

  it("shows Suggestions with the number of pending suggestions as its badge, and hides the badge at zero", async () => {
    serve({ ...healthy, "/api/suggestions/summary": { body: { counts: { pending: 3, accepted: 1, rejected: 0 }, pending: 3, series: [] } } });
    const first = show();
    expect(await screen.findByRole("link", { name: "Suggestions 3 pending" })).toHaveAttribute("href", "/suggestions");
    first.unmount();
    serve({ ...healthy, "/api/suggestions/summary": { body: { counts: { pending: 0, accepted: 2, rejected: 1 }, pending: 0, series: [] } } });
    show();
    const link = await screen.findByRole("link", { name: "Suggestions" });
    expect(link).not.toHaveTextContent("0");
  });

  it("moves between pages by link", async () => {
    serve(healthy);
    show();
    await userEvent.click(screen.getByRole("link", { name: "Activity" }));
    expect(await screen.findByRole("heading", { name: "Activity" })).toBeInTheDocument();
  });

  it("sends the root and an unknown route to the Library", async () => {
    serve(healthy);
    show("/nowhere");
    expect(await screen.findByRole("textbox", { name: "Search by title" })).toBeInTheDocument();
  });

  it("shows the kept-catalog banner with Sync now", async () => {
    serve({
      ...healthy,
      "/api/catalog/status": {
        body: { synced_at: Date.now() / 1000 - 3600, attempted_at: null, status: "kept", warning: "Bazarr timed out.", items: 3 },
      },
    });
    show();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Bazarr could not be read.");
    expect(within(alert).getByRole("button", { name: "Sync now" })).toBeInTheDocument();
  });

  it("blocks the page with the session overlay when a call answers 401", async () => {
    serve({
      "/api/status": { status: 401, body: { error: "authentication required" } },
      "/api/catalog/status": healthy["/api/catalog/status"],
      "/api/auth/me": healthy["/api/auth/me"],
    });
    show();
    await waitFor(() => expect(screen.getByRole("dialog")).toHaveTextContent("Your session expired."));
    expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
  });

  it("remembers the last visited Library route when leaving and returning, and returns to /library on second tap", async () => {
    serve({
      ...healthy,
      "/api/catalog/series/1": { body: seriesPage([]) },
      "/api/library/series/9/units": { body: { languages: ["vi"], units: [] } },
      "/api/queue": { body: { counts: {}, total: 0, daily_quota_pause: null, providers: [], processing: [], pending: [], deferred: [], done: [], failed: [] } },
    });
    show("/series/1/episodes");
    expect(await screen.findByRole("heading", { name: "Arcane" })).toBeInTheDocument();

    // Leave Library area for Activity, then click Library -> returns to /series/1/episodes.
    const nav = screen.getByRole("navigation", { name: "Main" });
    await userEvent.click(within(nav).getByRole("link", { name: "Activity" }));
    expect(await screen.findByRole("heading", { name: "Activity" })).toBeInTheDocument();
    expect(within(nav).getByRole("link", { name: "Library" })).toHaveAttribute("href", "/series/1/episodes");
    await userEvent.click(within(nav).getByRole("link", { name: "Library" }));
    expect(await screen.findByRole("heading", { name: "Arcane" })).toBeInTheDocument();

    // While already inside Library area, Library link points back to /library.
    expect(within(nav).getByRole("link", { name: "Library" })).toHaveAttribute("href", "/library");
    await userEvent.click(within(nav).getByRole("link", { name: "Library" }));
    expect(await screen.findByRole("textbox", { name: "Search by title" })).toBeInTheDocument();
  });
});

describe("In progress", () => {
  const progress = {
    "/api/progress": {
      body: {
        counts: { needs_you: 1, working: 0, waiting: 0, finished: 0 },
        rows: [progressRow({ group: "needs_you", steps: [{ id: "review", state: "needs_you" }] })],
      },
    },
  };

  it("opens one line per episode from any page, each leading to it", async () => {
    serve({ ...healthy, ...progress });
    show("/activity");
    await userEvent.click(await screen.findByRole("button", { name: "1 needs you" }));
    const sheet = await screen.findByRole("dialog");
    expect(within(sheet).getByRole("link", { name: /Arcane · S01E04/ })).toHaveAttribute("href", "/unit/7?lang=vi");
    expect(within(sheet).getByRole("link", { name: "Open Activity" })).toBeInTheDocument();
  });

  it("closes when the address changes under it (Back, or a typed address)", async () => {
    serve({ ...healthy, ...progress });
    const { router } = show("/activity");
    await userEvent.click(await screen.findByRole("button", { name: "1 needs you" }));
    await screen.findByRole("dialog");
    await act(() => router.navigate("/library"));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    await act(() => router.navigate(-1));
    await screen.findByRole("heading", { name: "Activity" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("puts what needs the person on the home page", async () => {
    serve({ ...healthy, ...progress });
    show("/library");
    const block = await screen.findByRole("region", { name: "In progress" });
    expect(block).toHaveTextContent("Ready for your review");
  });

  it("sends the old address of the inbox to Suggestions", async () => {
    serve(healthy);
    show("/review?tab=history");
    expect(await screen.findByRole("heading", { name: "Suggestions" })).toBeInTheDocument();
  });
});
