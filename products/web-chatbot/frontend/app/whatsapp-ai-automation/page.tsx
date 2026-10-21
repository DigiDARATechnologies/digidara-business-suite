import { ChannelLanding } from "../../components/marketing/ChannelLanding";
import { getAutomation } from "../../lib/marketing";

const automation = getAutomation("whatsapp-ai-automation");

export const metadata = {
  title: "WhatsApp AI Automation — reply to every customer instantly | DigiDARA Automation",
  description: automation.sub,
};

export default function Page() {
  return <ChannelLanding a={automation} />;
}
