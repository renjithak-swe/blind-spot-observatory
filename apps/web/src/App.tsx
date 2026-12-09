import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./shared/components/Layout";
import { WelcomePage } from "./features/welcome/pages/WelcomePage";
import { MapExplorePage } from "./features/explore/pages/MapExplorePage";
import { PlaceObservatoryPage } from "./features/explore/pages/PlaceObservatoryPage";
import { InvestigationListPage } from "./features/investigations/pages/InvestigationListPage";
import { InvestigationDetailPage } from "./features/investigations/pages/InvestigationDetailPage";
import { HandoffPage } from "./features/handoff/HandoffPage";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Landing — dark hero, no sidebar */}
        <Route path="/" element={<WelcomePage />} />
        {/* Map exploration — full viewport, no sidebar */}
        <Route path="/map" element={<MapExplorePage />} />
        {/* Comparison studio — area exploration before investigation */}
        <Route path="/explore/place" element={<PlaceObservatoryPage />} />
        <Route path="/explore/compare" element={<PlaceObservatoryPage />} />
        {/* Investigation workspace — sidebar layout */}
        {/* Guest -> signed-in handoff (M03-S2) */}
        <Route path="/handoff" element={<HandoffPage />} />
        <Route path="/investigations" element={<Layout><InvestigationListPage /></Layout>} />
        <Route path="/investigations/:id" element={<Layout><InvestigationDetailPage /></Layout>} />
      </Routes>
    </BrowserRouter>
  );
}
