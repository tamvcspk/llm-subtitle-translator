import { MantineProvider } from "@mantine/core";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createHashRouter, RouterProvider } from "react-router";
import { ApiError } from "./api/client";
import { AppRoutes } from "./routes";
import { theme } from "./theme";

export function makeQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // A 401 raises the session overlay and any other 4xx (a series that is not there) is the answer: asking again
        // only repeats it. Other failures (network, 5xx) get one more try.
        retry: (count, error) => !(error instanceof ApiError && error.status >= 400 && error.status < 500) && count < 1,
        refetchOnWindowFocus: true,
      },
    },
  });
}

const queryClient = makeQueryClient();
// A data router, so a page with unsaved work can hold a navigation back (`useBlocker`); the routes themselves are `AppRoutes`.
const router = createHashRouter([{ path: "*", element: <AppRoutes /> }]);

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <MantineProvider theme={theme} defaultColorScheme="auto">
        <RouterProvider router={router} />
      </MantineProvider>
    </QueryClientProvider>
  );
}
