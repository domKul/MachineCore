import FolderEditor from "../../folder-editor";

export default async function NewFolderPage({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = await params;
  return <FolderEditor projectId={projectId} />;
}
