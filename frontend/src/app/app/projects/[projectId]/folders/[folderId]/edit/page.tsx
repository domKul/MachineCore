import FolderEditor from "../../../folder-editor";

export default async function EditFolderPage({
  params,
}: {
  params: Promise<{ projectId: string; folderId: string }>;
}) {
  const { projectId, folderId } = await params;
  return <FolderEditor projectId={projectId} folderId={folderId} />;
}
