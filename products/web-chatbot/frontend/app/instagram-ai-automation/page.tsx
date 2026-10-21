import { ChannelLanding } from "../../components/marketing/ChannelLanding";
import { getAutomation } from "../../lib/marketing";

const automation = getAutomation("instagram-ai-automation");

export const metadata = {
  title: "Instagram AI Automation — turn DMs into qualified leads | DigiDARA Automation",
  description: automation.sub,
};

export default function Page() {
  return <ChannelLanding a={automation} />;
}
