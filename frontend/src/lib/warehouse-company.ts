import { apiRequest } from "@/lib/api";

type Company = { id: string; name: string };
type CompanyList = { active_organization_id: string | null; organizations: Company[] };

export async function resolveWarehouseCompany(signal: AbortSignal): Promise<Company | null> {
  const data = await apiRequest<CompanyList>("/api/v1/organizations/", { signal });
  if (signal.aborted) return null;
  const active = data.organizations.find(item => item.id === data.active_organization_id);
  if (active) return active;
  if (data.organizations.length !== 1) return null;
  const result = await apiRequest<{ organization: Company }>("/api/v1/organizations/switch/", {
    method: "POST",
    body: JSON.stringify({ organization_id: data.organizations[0].id }),
    signal,
  });
  return result.organization;
}
