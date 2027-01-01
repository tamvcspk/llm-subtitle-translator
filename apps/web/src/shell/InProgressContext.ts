import { createContext } from "react";

/** Opens the `In progress` sheet of the shell; does nothing outside it. */
export const OpenInProgress = createContext<() => void>(() => {});
