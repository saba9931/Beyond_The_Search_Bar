"use client";

import { CalendarClock, Globe, PlugZap, Repeat, ShieldCheck } from "lucide-react";

import { Section } from "@/components/section";
import { IntegrationsView, PulseView, WebsiteView } from "@/views/automation";

export default function AutomationPage() {
  return (
    <Section
      title="Automation"
      lede="Keep the loop running on its own: a scheduled pulse, your own website as source material, and findings pushed into the CRM and tools your team already uses."
      help={{
        id: "automation",
        steps: [
          { icon: Repeat, title: "Pulse", text: "The panel is asked on a schedule; every round is measured and analysed automatically." },
          { icon: Globe, title: "Your website", text: "Your own pages become the starting point for every content brief, after you approve them." },
          { icon: ShieldCheck, title: "Signed events", text: "Findings go to your CRM or Slack as signed webhooks, or as CSV exports." },
        ],
      }}
      tabs={[
        { id: "pulse", label: "Weekly pulse", description: "Run the panel on a schedule.", icon: CalendarClock, content: <PulseView /> },
        { id: "website", label: "Brand website", description: "Read your site for briefs.", icon: Globe, content: <WebsiteView /> },
        { id: "integrations", label: "CRM and exports", description: "Webhooks and CSV files.", icon: PlugZap, content: <IntegrationsView /> },
      ]}
    />
  );
}
