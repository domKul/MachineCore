import ProjectMap from "./project-map";

export default async function ProjectPage({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = await params;
  return <ProjectMap projectId={projectId} />;
}
