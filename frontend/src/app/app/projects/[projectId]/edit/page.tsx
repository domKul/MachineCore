import ProjectEditor from "../project-editor";

export default async function EditProjectPage({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = await params;
  return <ProjectEditor projectId={projectId} />;
}
