import { ChannelLanding } from "../../components/marketing/ChannelLanding";
import { getAutomation } from "../../lib/marketing";

const automation = getAutomation("facebook-messenger-ai-automation");

export const metadata = {
  title: "Facebook Messenger AI Automation — answer your Page 24/7 | DigiDARA Automation",
  description: automation.sub,
};

export default function Page() {
  return <ChannelLanding a={automation} />;
}
