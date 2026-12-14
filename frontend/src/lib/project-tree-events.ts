export const PROJECT_TREE_REFRESH_EVENT = "machinecore:project-tree-refresh";

export function notifyProjectTreeChanged(projectId: string) {
  window.dispatchEvent(
    new CustomEvent(PROJECT_TREE_REFRESH_EVENT, { detail: { projectId } }),
  );
}
