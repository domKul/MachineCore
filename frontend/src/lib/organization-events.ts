export const ORGANIZATION_CHANGED_EVENT = "machinecore:organization-changed";

export function notifyOrganizationChanged() {
  window.dispatchEvent(new Event(ORGANIZATION_CHANGED_EVENT));
}
