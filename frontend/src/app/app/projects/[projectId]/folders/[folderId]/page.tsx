import FolderTasks from "./folder-tasks";

export default async function FolderPage({
  params,
}: {
  params: Promise<{ projectId: string; folderId: string }>;
}) {
  const { projectId, folderId } = await params;
  return <FolderTasks projectId={projectId} folderId={folderId} />;
}
