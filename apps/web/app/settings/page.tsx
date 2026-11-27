import { Settings2 } from "lucide-react";

import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { SettingsClient } from "@/components/SettingsClient";
import { safeServerFetch } from "@/lib/api";
import type { CampaignResponse, IntegrationStatus } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function SettingsPage() {
  const [campaignResult, integrationResult] = await Promise.all([
    safeServerFetch<CampaignResponse>("/campaign"),
    safeServerFetch<IntegrationStatus>("/integrations/status"),
  ]);

  if (!campaignResult.data || !integrationResult.data) {
    return <PageUnavailable message={campaignResult.error ?? integrationResult.error} />;
  }

  return (
    <>
      <PageHeader
        eyebrow="Workspace settings"
        title={
          <>
            Tune the <span className="serif-italic">feedback loop.</span>
          </>
        }
        subtitle="Set the calling window, choose the questions and see exactly what is connected."
        actions={
          <span className="settings-badge">
            <Settings2 size={15} /> Sahyadri Roadways
          </span>
        }
      />

      <SettingsClient
        campaign={campaignResult.data.campaign}
        questions={campaignResult.data.questions}
        integration={integrationResult.data}
      />
    </>
  );
}
