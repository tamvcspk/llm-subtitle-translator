import { Navigate, Route, Routes, useLocation } from "react-router";
import { Activity } from "./pages/Activity";
import { Backups } from "./pages/Backups";
import { Logs } from "./pages/Logs";
import { Episodes } from "./pages/Episodes";
import { Compare } from "./pages/Compare";
import { Home } from "./pages/Home";
import { Insights } from "./pages/Insights";
import { MovieGlossary } from "./pages/MovieGlossary";
import { Review } from "./pages/Review";
import { Series } from "./pages/Series";
import { Settings } from "./pages/Settings";
import { SeriesContextTab } from "./pages/series/ContextTab";
import { GlossaryView, SeriesGlossary } from "./pages/series/GlossaryTab";
import { SeriesStyle } from "./pages/series/StyleTab";
import { Corrections } from "./pages/unit/Corrections";
import { UnitStyle } from "./pages/unit/StyleTab";
import { Context } from "./pages/unit/Context";
import { History } from "./pages/unit/History";
import { Retranslate } from "./pages/unit/Retranslate";
import { Review as PrepareReview } from "./pages/unit/Review";
import { Speakers } from "./pages/unit/Speakers";
import { Subtitles } from "./pages/unit/Subtitles";
import { Watch } from "./pages/unit/Watch";
import { Unit } from "./pages/Unit";
import { Shell } from "./shell/Shell";

/** `#/review` was the inbox's address until it was named Suggestions (FR-24.5); a bookmark still lands there. */
function OldReview() {
  const { search } = useLocation();
  return <Navigate to={{ pathname: "/suggestions", search }} replace />;
}

/** Hash routes (`#/activity`): the console runs in an iframe of Organizr and must survive a reload. */
export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<Navigate to="/library" replace />} />
        <Route path="library" element={<Home />} />
        <Route path="series/:id" element={<Series />}>
          <Route index element={<Navigate to="episodes" replace />} />
          <Route path="episodes" element={<Episodes />} />
          <Route path="style" element={<SeriesStyle />} />
          <Route path="glossary" element={<SeriesGlossary />} />
          {/* The three tabs became one (P20a): an old bookmark lands on the same thing inside Glossary. */}
          <Route path="characters" element={<GlossaryView view="list" section="characters" />} />
          <Route path="context" element={<SeriesContextTab />} />
          <Route path="suggestions" element={<GlossaryView view="triage" />} />
          <Route path="*" element={<Navigate to="episodes" replace />} />
        </Route>
        <Route path="unit/:id/compare/:version" element={<Compare />} />
        <Route path="unit/:id/glossary" element={<MovieGlossary />} />
        <Route path="unit/:id" element={<Unit />}>
          <Route index element={<Navigate to="subtitles" replace />} />
          <Route path="subtitles" element={<Subtitles />} />
          <Route path="corrections" element={<Corrections />} />
          <Route path="retranslate" element={<Retranslate />} />
          <Route path="history" element={<History />} />
          <Route path="context" element={<Context />} />
          <Route path="speakers" element={<Speakers />} />
          <Route path="review" element={<PrepareReview />} />
          <Route path="watch" element={<Watch />} />
          <Route path="style" element={<UnitStyle />} />
          <Route path="*" element={<Navigate to="subtitles" replace />} />
        </Route>
        <Route path="suggestions" element={<Review />} />
        <Route path="review" element={<OldReview />} />
        <Route path="insights" element={<Insights />} />
        <Route path="activity" element={<Activity />} />
        <Route path="settings" element={<Settings />} />
        <Route path="backups" element={<Backups />} />
        <Route path="logs" element={<Logs />} />
        <Route path="*" element={<Navigate to="/library" replace />} />
      </Route>
    </Routes>
  );
}
