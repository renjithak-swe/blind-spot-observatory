import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./shared/components/Layout";
import { WelcomePage } from "./features/welcome/pages/WelcomePage";
import { MapExplorePage } from "./features/explore/pages/MapExplorePage";
import { PlaceObservatoryPage } from "./features/explore/pages/PlaceObservatoryPage";
import { ComparisonStudioPage } from "./features/explore/pages/ComparisonStudioPage";
import { InvestigationListPage } from "./features/investigations/pages/InvestigationListPage";
import { InvestigationDetailPage } from "./features/investigations/pages/InvestigationDetailPage";
import { BlindSpotExplorerPage } from "./features/missingness/BlindSpotExplorerPage";
import { AtlasPage } from "./features/atlas/AtlasPage";
import { WaysOfKnowingPage } from "./features/questions/WaysOfKnowingPage";
import { QuestionLabPage } from "./features/questions/QuestionLabPage";
import { HowItWorksPage } from "./features/welcome/pages/HowItWorksPage";
import { DraftListPage, DraftWorkspacePage } from "./features/drafts/DraftWorkspacePage";
import { ImageCreditsPage } from "./features/welcome/pages/ImageCreditsPage";
import { GovernancePage, MyContributionsPage, ReviewQueuePage, ReviewRecordPage } from "./features/reviews/ReviewGovernancePage";
import { PerspectivesGatewayPage } from "./features/perspectives/PerspectivesGatewayPage";
import { PathwayPage } from "./features/perspectives/PathwayPage";
import { ProposalDesignPage, ProposalStudioPage, ProposalWorkspacePage } from "./features/proposals/ProposalStudioPages";
import { ConstellationPage } from "./features/constellation/ConstellationPage";
import { HandoffPage } from "./features/handoff/HandoffPage";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Landing — dark hero, no sidebar */}
        <Route path="/" element={<WelcomePage />} />
        {/* Map exploration — full viewport, no sidebar */}
        <Route path="/how-it-works" element={<HowItWorksPage />} />
        <Route path="/perspectives" element={<PerspectivesGatewayPage />} />
        <Route path="/perspectives/:slug" element={<PathwayPage />} />
        <Route path="/perspectives/:slug/:cid" element={<PathwayPage />} />
        <Route path="/proposals" element={<ProposalStudioPage />} />
        <Route path="/proposals/new" element={<ProposalDesignPage />} />
        <Route path="/proposals/:id" element={<ProposalWorkspacePage />} />
        <Route path="/review" element={<MyContributionsPage />} />
        <Route path="/review/queue" element={<ReviewQueuePage />} />
        <Route path="/review/governance" element={<GovernancePage />} />
        <Route path="/review/contributions/:cid" element={<ReviewRecordPage />} />
        <Route path="/atlas" element={<AtlasPage />} />
        <Route path="/credits" element={<ImageCreditsPage />} />
        <Route path="/map" element={<MapExplorePage />} />
        {/* Comparison studio — area exploration before investigation */}
        <Route path="/explore/place" element={<PlaceObservatoryPage />} />
        <Route path="/explore/compare" element={<ComparisonStudioPage />} />
        {/* Blind Spot Explorer, Many Ways of Knowing and Question Lab: own routes. Guest = in-memory place; :id = saved investigation (opaque, authorised server-side). */}
        <Route path="/explore/blind-spots" element={<BlindSpotExplorerPage />} />
        <Route path="/explore/ways-of-knowing" element={<WaysOfKnowingPage />} />
        <Route path="/explore/question-lab" element={<QuestionLabPage />} />
        <Route path="/investigations/:id/compare" element={<ComparisonStudioPage />} />
        <Route path="/investigations/:id/perspectives" element={<ConstellationPage />} />
        <Route path="/investigations/:id/drafts" element={<DraftListPage />} />
        <Route path="/investigations/:id/drafts/:cid" element={<DraftWorkspacePage />} />
        <Route path="/investigations/:id/blind-spots" element={<BlindSpotExplorerPage />} />
        <Route path="/investigations/:id/ways-of-knowing" element={<WaysOfKnowingPage />} />
        <Route path="/investigations/:id/question-lab" element={<QuestionLabPage />} />
        {/* Investigation workspace — sidebar layout */}
        {/* Guest -> signed-in handoff */}
        <Route path="/handoff" element={<HandoffPage />} />
        <Route path="/investigations" element={<Layout><InvestigationListPage /></Layout>} />
        <Route path="/investigations/:id" element={<Layout><InvestigationDetailPage /></Layout>} />
      </Routes>
    </BrowserRouter>
  );
}
