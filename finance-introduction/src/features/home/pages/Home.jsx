import { useAuth } from "../../../context/AuthContext";
import PublicNav from "../components/PublicNav";
import EditorialHero from "../components/EditorialHero";
import IntelligenceStory from "../components/IntelligenceStory";
import CapabilityBento from "../components/CapabilityBento";
import AskFinance from "../components/AskFinance";
import TrustPrinciples from "../components/TrustPrinciples";
import FinalAction from "../components/FinalAction";
import PublicFooter from "../components/PublicFooter";
import "../styles/homepage.css";

export default function Home() {
  const { user, initializing } = useAuth();
  const isAuthenticated = !initializing && Boolean(user);

  return (
    <div id="top" className="public-site dd-home">
      <PublicNav isAuthenticated={isAuthenticated} />
      <main>
        <EditorialHero isAuthenticated={isAuthenticated} />
        <IntelligenceStory />
        <CapabilityBento />
        <AskFinance isAuthenticated={isAuthenticated} />
        <TrustPrinciples />
        <FinalAction />
      </main>
      <PublicFooter isAuthenticated={isAuthenticated} />
    </div>
  );
}
