import { ChannelLanding } from "../../components/marketing/ChannelLanding";
import { getAutomation } from "../../lib/marketing";

const automation = getAutomation("website-ai-chatbot");

export const metadata = {
  title: "Website AI Chatbot — answer every visitor and capture every lead | DigiDARA Automation",
  description: automation.sub,
};

export default function Page() {
  return <ChannelLanding a={automation} />;
}
