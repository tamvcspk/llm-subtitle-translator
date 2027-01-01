import { useEffect } from "react";
import { useBlocker } from "react-router";
import { ConfirmSheet } from "../../components/ConfirmSheet";

/**
 * Asks before leaving with lines not saved (the draft stays in this browser tab either way). Rendered only while there are
 * some: a blocker that has nothing to hold makes the router warn about an address typed by hand.
 */
export function LeaveGuard({ lines }: { lines: number }) {
  const leaving = useBlocker(({ currentLocation, nextLocation }) => currentLocation.pathname !== nextLocation.pathname);
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => event.preventDefault(); // the browser's own question, for a reload or a close
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, []);

  return (
    <ConfirmSheet
      opened={leaving.state === "blocked"}
      onClose={() => leaving.reset?.()}
      title="Leave without saving?"
      confirm="Leave"
      cancel="Stay"
      pending={false}
      error={null}
      onConfirm={() => leaving.proceed?.()}
    >
      {lines} {lines === 1 ? "line is" : "lines are"} not saved. The draft stays in this browser tab until you Save or Discard it, but
      the subtitle file is not changed.
    </ConfirmSheet>
  );
}
