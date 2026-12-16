export const PROJECT_TREE_REFRESH_EVENT = "machinecore:project-tree-refresh";
export const PROJECTS_CHANGED_EVENT = "machinecore:projects-changed";

export function notifyProjectsChanged() {
  window.dispatchEvent(new Event(PROJECTS_CHANGED_EVENT));
}

export function notifyProjectTreeChanged(projectId: string) {
  window.dispatchEvent(
    new CustomEvent(PROJECT_TREE_REFRESH_EVENT, { detail: { projectId } }),
  );
}
