"use client";

import "@xyflow/react/dist/style.css";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Background,
  Controls,
  Handle,
  MiniMap,
  NodeToolbar,
  Panel,
  Position,
  ReactFlow,
  useNodesState,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import { memo, type CSSProperties, type FormEvent, useCallback, useEffect, useMemo, useState } from "react";

import { AppNav, type AppUser } from "@/app/app-nav";
import { Modal } from "@/components/modal";
import { FOLDER_COLORS, FolderColorPicker } from "@/components/folder-color-picker";
import { apiErrorMessage, apiRequest } from "@/lib/api";
import { getConnectionSides, resolveMapPosition } from "@/lib/project-map-layout";
import { notifyProjectTreeChanged } from "@/lib/project-tree-events";

type Progress = { progress_percent: number; tasks_completed: number; tasks_total: number };
type MapTask = { id: string; title: string; is_completed: boolean; is_archived: boolean };
type Folder = {
  id: string;
  project_id: string;
  name: string;
  description: string;
  color: string;
  sort_order: number;
  is_archived: boolean;
  parent_folder_id: string | null;
  tasks: MapTask[];
} & Progress;
type ArchivedFolder = { id: string; name: string; parent_folder_id: string | null; is_archived: boolean };
type SavedPosition = { node_kind: "project" | "folder"; node_id: string; x: number; y: number };
type Project = { id: string; name: string; description: string; is_archived: boolean };
type Permissions = { manage_project: boolean; edit_content: boolean; manage_members: boolean };
type Workspace = {
  project: Project;
  folders: Folder[];
  progress: Progress;
  map_positions: SavedPosition[];
  permissions: Permissions;
};
type ProjectNodeData = {
  kind: "project";
  title: string;
  description: string;
  progress: Progress;
};
type FolderNodeData = {
  kind: "folder";
  title: string;
  description: string;
  color: string;
  progress: Progress;
  tasks: MapTask[];
  onOpen: () => void;
  onAddChild: () => void;
  canAddChild: boolean;
  editMode: boolean;
  expanded: boolean;
  editable: boolean;
  onToggleTask: (task: MapTask) => void;
};
type FlowNode = Node<ProjectNodeData | FolderNodeData, "project" | "folder">;

function folderDepth(folder: Folder, folders: Folder[]) {
  let depth = 0;
  let parentId = folder.parent_folder_id;
  while (parentId) {
    depth += 1;
    parentId = folders.find((item) => item.id === parentId)?.parent_folder_id ?? null;
  }
  return depth;
}

const ProjectNode = memo(function ProjectNode({ data }: NodeProps<FlowNode>) {
  if (data.kind !== "project") return null;
  return (
    <article className="map-project-node">
      <span className="map-node-kicker">Projekt</span>
      <strong>{data.title}</strong>
      <MapDescription description={data.description} />
      <span className="map-node-progress">{data.progress.progress_percent}%</span>
      <span className="map-node-tasks">{data.progress.tasks_completed}/{data.progress.tasks_total} zadań</span>
      <span className="map-node-progress-track"><span style={{ width: `${data.progress.progress_percent}%` }} /></span>
      <Handle id="source-top" type="source" position={Position.Top} />
      <Handle id="source-right" type="source" position={Position.Right} />
      <Handle id="source-bottom" type="source" position={Position.Bottom} />
      <Handle id="source-left" type="source" position={Position.Left} />
    </article>
  );
});

const FolderNode = memo(function FolderNode({ data, selected }: NodeProps<FlowNode>) {
  if (data.kind !== "folder") return null;
  const status = data.progress.tasks_total === 0
    ? "Brak zadań"
    : data.progress.progress_percent === 100
      ? "Ukończony"
      : data.progress.progress_percent === 0
        ? "Nierozpoczęty"
        : "W trakcie";
  return (
    <article className={`map-folder-node ${data.progress.progress_percent === 100 && data.progress.tasks_total ? "is-complete" : ""}${selected ? " is-selected" : ""}`} style={{ "--folder-accent": data.color } as CSSProperties}>
      <span className="map-node-kicker">Folder</span>
      <strong>{data.title}</strong>
      <MapDescription description={data.description} />
      <span className="map-node-progress">{data.progress.progress_percent}% · {status}</span>
      <span className="map-node-tasks">{data.progress.tasks_completed}/{data.progress.tasks_total} zadań</span>
      <span className="map-node-progress-track"><span style={{ width: `${data.progress.progress_percent}%` }} /></span>
      {data.expanded && data.tasks.length > 0 && <div className="map-node-task-list" onClick={(event) => event.stopPropagation()} onPointerDown={(event) => event.stopPropagation()}>
        {data.tasks.map((task) => <label className={task.is_completed ? "is-complete" : ""} key={task.id}>
          <input aria-label={`${task.is_completed ? "Odhacz" : "Oznacz jako ukończone"}: ${task.title}`} checked={task.is_completed} disabled={!data.editable} onChange={() => data.onToggleTask(task)} type="checkbox" />
          <span>{task.title}</span>
        </label>)}
      </div>}
      {data.editMode && <NodeToolbar isVisible={selected} position={Position.Top}>
        <div className="map-node-toolbar"><button className="button button-quiet" onClick={data.onOpen} type="button">Otwórz folder</button>{data.canAddChild && <button className="button button-primary" onClick={data.onAddChild} type="button">+ Podfolder</button>}</div>
      </NodeToolbar>}
      <Handle id="target-top" type="target" position={Position.Top} />
      <Handle id="target-right" type="target" position={Position.Right} />
      <Handle id="target-bottom" type="target" position={Position.Bottom} />
      <Handle id="target-left" type="target" position={Position.Left} />
      <Handle id="source-top" type="source" position={Position.Top} />
      <Handle id="source-right" type="source" position={Position.Right} />
      <Handle id="source-bottom" type="source" position={Position.Bottom} />
      <Handle id="source-left" type="source" position={Position.Left} />
    </article>
  );
});

const nodeTypes = { project: ProjectNode, folder: FolderNode };

function MapDescription({ description }: { description: string }) {
  if (!description.trim()) return null;
  return <details className="map-description-disclosure" onClick={(event) => event.stopPropagation()} onPointerDown={(event) => event.stopPropagation()}>
    <summary>Opis</summary>
    <div>{description}</div>
  </details>;
}

const ProjectMapCanvas = memo(function ProjectMapCanvas({
  workspace,
  editMode,
  selectedFolderId,
  onSelectFolder,
  onOpenFolder,
  onAddChild,
  onToggleTask,
  onNodeDragStop,
}: {
  workspace: Workspace;
  editMode: boolean;
  selectedFolderId: string | null;
  onSelectFolder: (folderId: string | null) => void;
  onOpenFolder: (folderId: string) => void;
  onAddChild: (parentId: string | null) => void;
  onToggleTask: (folderId: string, task: MapTask) => void;
  onNodeDragStop: (event: unknown, node: FlowNode, allNodes: FlowNode[]) => void;
}) {
  const [nodes, setNodes, onNodesChange] = useNodesState<FlowNode>([]);
  const [miniMapOpen, setMiniMapOpen] = useState(false);
  const positions = useMemo(() => new Map(
    workspace.map_positions.map((position) => [`${position.node_kind}:${position.node_id}`, position]),
  ), [workspace.map_positions]);

  useEffect(() => {
    setNodes((current) => {
      const currentPositions = new Map(current.map((node) => [node.id, node.position]));
      const projectPosition = positions.get(`project:${workspace.project.id}`);
      const nextNodes: FlowNode[] = [{
        id: workspace.project.id,
        type: "project",
        position: resolveMapPosition(
          currentPositions.get(workspace.project.id),
          projectPosition,
          { x: 0, y: 0 },
        ),
        data: { kind: "project", title: workspace.project.name, description: workspace.project.description, progress: workspace.progress },
        draggable: workspace.permissions.edit_content,
      }];
      workspace.folders.forEach((folder, index) => {
        const key = `folder:${folder.id}`;
        const position = positions.get(key);
        const angle = -Math.PI / 2 + Math.PI * (3 - Math.sqrt(5)) * index;
        const radius = 360 * Math.sqrt(index + 1);
        const parentPosition = folder.parent_folder_id
          ? currentPositions.get(folder.parent_folder_id) ?? positions.get(`folder:${folder.parent_folder_id}`)
          : undefined;
        const fallback = parentPosition
          ? { x: parentPosition.x + 350, y: parentPosition.y }
          : { x: radius * Math.cos(angle), y: radius * Math.sin(angle) };
        nextNodes.push({
          id: folder.id,
          type: "folder",
          position: resolveMapPosition(currentPositions.get(folder.id), position, fallback),
          data: {
            kind: "folder",
            title: folder.name,
            description: folder.description,
            color: folder.color,
            progress: folder,
            tasks: folder.tasks,
            onOpen: () => onOpenFolder(folder.id),
            onAddChild: () => onAddChild(folder.id),
            canAddChild: workspace.permissions.manage_project,
            editMode: false,
            expanded: selectedFolderId === folder.id,
            editable: workspace.permissions.edit_content,
            onToggleTask: (task) => onToggleTask(folder.id, task),
          },
          draggable: workspace.permissions.edit_content,
        });
      });
      return nextNodes;
    });
  }, [onAddChild, onOpenFolder, onToggleTask, positions, selectedFolderId, setNodes, workspace]);

  useEffect(() => {
    setNodes((current) => current.map((node) => {
      if (node.type !== "folder" || node.data.kind !== "folder") return node;
      const selected = editMode && node.id === selectedFolderId;
      if (node.selected === selected && node.data.editMode === editMode) return node;
      return { ...node, selected, data: { ...node.data, editMode } };
    }));
  }, [editMode, selectedFolderId, setNodes]);

  const edges = useMemo<Edge[]>(() => {
    const nodePositions = new Map(nodes.map((node) => [node.id, node.position]));
    return workspace.folders.map((folder) => {
      const position = nodePositions.get(folder.id) ?? positions.get(`folder:${folder.id}`);
      const parentId = folder.parent_folder_id ?? workspace.project.id;
      const sourcePosition = nodePositions.get(parentId)
        ?? positions.get(`${folder.parent_folder_id ? "folder" : "project"}:${parentId}`);
      const { sourceSide, targetSide } = getConnectionSides(sourcePosition, position);
      return {
        id: `${workspace.project.id}-${folder.id}`,
        source: folder.parent_folder_id ?? workspace.project.id,
        target: folder.id,
        sourceHandle: `source-${sourceSide}`,
        targetHandle: `target-${targetSide}`,
        type: "smoothstep",
        selectable: false,
        deletable: false,
        style: { stroke: folder.color, strokeWidth: 2 },
      };
    });
  }, [nodes, positions, workspace.folders, workspace.project.id]);

  const handleNodeClick = useCallback((_event: unknown, node: FlowNode) => {
    if (node.type === "folder") onSelectFolder(selectedFolderId === node.id ? null : node.id);
    else onSelectFolder(null);
  }, [onSelectFolder, selectedFolderId]);

  return (
    <ReactFlow<FlowNode>
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      nodeOrigin={[0.5, 0.5]}
      fitView
      fitViewOptions={{ padding: 0.2, maxZoom: 1.15 }}
      nodesConnectable={false}
      edgesReconnectable={false}
      deleteKeyCode={null}
      nodesDraggable={workspace.permissions.edit_content}
      onNodeClick={handleNodeClick}
      onNodesChange={onNodesChange}
      onNodeDragStop={onNodeDragStop}
      minZoom={0.15}
      maxZoom={2}
      aria-label={`Mapa projektu ${workspace.project.name}`}
    >
      <Background color="#2c394b" gap={24} size={1} />
      <Controls position="bottom-right" showInteractive={false} />
      {miniMapOpen && <MiniMap
        position="top-left"
        pannable
        zoomable
        style={{ width: 180, height: 120, top: 46, left: 10, borderRadius: 9 }}
        nodeColor={(node) => {
          if (node.type === "project") return "#7ea8ff";
          const data = node.data as FolderNodeData;
          return data.color;
        }}
      />}
      <Panel position="bottom-left" className="map-minimap-panel">
        <button className="map-minimap-toggle" aria-label={miniMapOpen ? "Ukryj podgląd mapy" : "Pokaż podgląd mapy"} onClick={() => setMiniMapOpen((open) => !open)} type="button">{miniMapOpen ? "Ukryj podgląd" : "Podgląd mapy"} <span aria-hidden="true">{miniMapOpen ? "⌄" : "⌃"}</span></button>
      </Panel>
    </ReactFlow>
  );
});

export default function ProjectMap({ projectId }: { projectId: string }) {
  const router = useRouter();
  const [user, setUser] = useState<AppUser | null>(null);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [mapSaveState, setMapSaveState] = useState<"saved" | "saving" | "error">("saved");
  const [selectedFolderId, setSelectedFolderId] = useState<string | null>(null);
  const [editMode, setEditMode] = useState(false);
  const [projectModalOpen, setProjectModalOpen] = useState(false);
  const [folderModalOpen, setFolderModalOpen] = useState(false);
  const [editingFolderId, setEditingFolderId] = useState<string | null>(null);
  const [formName, setFormName] = useState("");
  const [formDescription, setFormDescription] = useState("");
  const [parentFolderId, setParentFolderId] = useState<string | null>(null);
  const [formColor, setFormColor] = useState(FOLDER_COLORS[0].value);
  const [showArchivedFolders, setShowArchivedFolders] = useState(false);
  const [archivedFolders, setArchivedFolders] = useState<ArchivedFolder[]>([]);

  const load = useCallback(async () => {
    try {
      const [me, result] = await Promise.all([
        apiRequest<{ user: AppUser }>("/api/v1/auth/me/"),
        apiRequest<Workspace>(`/api/v1/projects/${projectId}/`),
      ]);
      setUser(me.user);
      setWorkspace(result);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
      if (apiErrorMessage(requestError).toLowerCase().includes("zaloguj")) router.replace("/login");
    }
  }, [projectId, router]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  const defaultFolderColor = FOLDER_COLORS[(workspace?.folders.length ?? 0) % FOLDER_COLORS.length].value;
  const openFolderCreate = useCallback((parentId: string | null) => {
    setEditingFolderId(null);
    setFormName("");
    setFormDescription("");
    setParentFolderId(parentId);
    setFormColor(defaultFolderColor);
    setFolderModalOpen(true);
  }, [defaultFolderColor]);

  const openFolder = useCallback((folderId: string) => {
    router.push(`/app/projects/${projectId}/folders/${folderId}`);
  }, [projectId, router]);

  const selectFolder = useCallback((folderId: string | null) => setSelectedFolderId(folderId), []);

  const toggleMapTask = useCallback(async (folderId: string, task: MapTask) => {
    if (!workspace?.permissions.edit_content || pending) return;
    setPending(true);
    setError("");
    try {
      await apiRequest(`/api/v1/projects/tasks/${task.id}/complete/`, {
        method: "POST",
        body: JSON.stringify({ completed: !task.is_completed }),
      });
      await load();
      setSelectedFolderId(folderId);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }, [load, pending, workspace?.permissions.edit_content]);

  async function archiveFolder(folder: Folder) {
    if (!workspace?.permissions.manage_project) return;
    if (!window.confirm(`Zarchiwizować teczkę „${folder.name}” wraz z podteczkami? Dane pozostaną możliwe do przywrócenia.`)) return;
    setPending(true);
    setError("");
    try {
      await apiRequest(`/api/v1/projects/folders/${folder.id}/archive/`, {
        method: "POST",
        body: JSON.stringify({ archived: true }),
      });
      notifyProjectTreeChanged(projectId);
      setSelectedFolderId(null);
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function restoreFolder(folder: ArchivedFolder) {
    setPending(true);
    setError("");
    try {
      await apiRequest(`/api/v1/projects/folders/${folder.id}/archive/`, {
        method: "POST",
        body: JSON.stringify({ archived: false }),
      });
      notifyProjectTreeChanged(projectId);
      await load();
      const result = await apiRequest<{ folders: ArchivedFolder[] }>(
        `/api/v1/projects/${projectId}/folders/?include_archived=true`,
      );
      setArchivedFolders(result.folders.filter((item) => item.is_archived));
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function toggleArchivedFolders() {
    if (showArchivedFolders) {
      setShowArchivedFolders(false);
      return;
    }
    setPending(true);
    setError("");
    try {
      const result = await apiRequest<{ folders: ArchivedFolder[] }>(
        `/api/v1/projects/${projectId}/folders/?include_archived=true`,
      );
      setArchivedFolders(result.folders.filter((item) => item.is_archived));
      setShowArchivedFolders(true);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  const savePositions = useCallback(async (_event: unknown, _node: FlowNode, allNodes: FlowNode[]) => {
    if (!workspace?.permissions.edit_content) return;
    const savedPositions = allNodes.map((node) => ({
      node_kind: node.type,
      node_id: node.id,
      x: node.position.x,
      y: node.position.y,
    }));
    setPending(true);
    setMapSaveState("saving");
    setError("");
    try {
      await apiRequest(`/api/v1/projects/${projectId}/map-layout/`, {
        method: "PUT",
        body: JSON.stringify({ positions: savedPositions }),
      });
      setWorkspace((current) => current ? { ...current, map_positions: savedPositions } : current);
      setMapSaveState("saved");
    } catch (requestError) {
      setMapSaveState("error");
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }, [projectId, workspace?.permissions.edit_content]);

  async function moveFolder(folderId: string, delta: number) {
    if (!workspace?.permissions.manage_project) return;
    const index = workspace.folders.findIndex((folder) => folder.id === folderId);
    const destination = index + delta;
    if (index < 0 || destination < 0 || destination >= workspace.folders.length) return;
    const ordered = [...workspace.folders];
    [ordered[index], ordered[destination]] = [ordered[destination], ordered[index]];
    setPending(true);
    setError("");
    try {
      const result = await apiRequest<{ folders: Folder[] }>(
        `/api/v1/projects/${projectId}/folders/reorder/`,
        { method: "POST", body: JSON.stringify({ folder_ids: ordered.map((folder) => folder.id) }) },
      );
      setWorkspace((current) => current ? { ...current, folders: result.folders } : current);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  function openProjectEditor() {
    if (!workspace) return;
    setFormName(workspace.project.name);
    setFormDescription(workspace.project.description);
    setProjectModalOpen(true);
  }

  function openFolderEditor(folder: Folder) {
    setEditingFolderId(folder.id);
    setFormName(folder.name);
    setFormDescription(folder.description);
    setFormColor(folder.color);
    setFolderModalOpen(true);
  }

  async function saveProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true); setError("");
    try {
      await apiRequest(`/api/v1/projects/${projectId}/`, { method: "PATCH", body: JSON.stringify({ name: formName, description: formDescription }) });
      setProjectModalOpen(false); await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
    finally { setPending(false); }
  }

  async function saveFolder(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true); setError("");
    try {
      const path = editingFolderId ? `/api/v1/projects/folders/${editingFolderId}/` : `/api/v1/projects/${projectId}/folders/`;
      await apiRequest(path, { method: editingFolderId ? "PATCH" : "POST", body: JSON.stringify({ name: formName, description: formDescription, color: formColor, ...(!editingFolderId ? { parent_folder_id: parentFolderId } : {}) }) });
      notifyProjectTreeChanged(projectId);
      setFolderModalOpen(false); setEditingFolderId(null); await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
    finally { setPending(false); }
  }

  if (!user || !workspace) {
    return (
      <main className="app-loading" role={error ? undefined : "status"}>
        {error ? <div className="load-error-state"><p role="alert">{error}</p><Link className="button button-secondary" href="/app/projects">Wróć do projektów</Link></div> : "Ładowanie mapy projektu…"}
      </main>
    );
  }

  return (
    <div className="app-page">
      <AppNav user={user} />
      <main className="content-wrap project-workspace-wrap">
        <nav aria-label="Okruszki nawigacyjne" className="breadcrumbs">
          <Link href="/app/projects">Projekty</Link><span aria-hidden="true">/</span><span>{workspace.project.name}</span>
        </nav>
        <div className="page-heading project-map-heading">
          <div>
            <p className="eyebrow">Mapa projektu</p>
            <h1>{workspace.project.name}</h1>
            {workspace.project.description ? <details className="workspace-description"><summary>Opis projektu</summary><p>{workspace.project.description}</p></details> : null}
            <p className="project-summary-line">
              {workspace.progress.progress_percent}% · {workspace.progress.tasks_completed}/{workspace.progress.tasks_total} ukończonych zadań
            </p>
          </div>
          <div className="project-map-actions">
            {workspace.permissions.edit_content && <span aria-label={mapSaveState === "saving" ? "Zapisywanie układu mapy" : mapSaveState === "error" ? "Nie udało się zapisać układu mapy" : "Układ mapy zapisany"} className={`map-save-indicator is-${mapSaveState}`} role="status" title={mapSaveState === "saving" ? "Zapisywanie mapy" : mapSaveState === "error" ? "Błąd zapisu mapy" : "Mapa zapisana"}><span aria-hidden="true" /></span>}
            {workspace.permissions.manage_project && <button aria-pressed={editMode} className={`button ${editMode ? "button-primary" : "button-secondary"}`} onClick={() => { setEditMode((value) => !value); setSelectedFolderId(null); }} type="button">{editMode ? "Zakończ edycję" : "Tryb edycji"}</button>}
            {workspace.permissions.manage_members && <Link className="button button-secondary" href={`/app/projects/${projectId}/members`}>Dostęp do projektu</Link>}
            {workspace.permissions.manage_project && <button className="button button-secondary" onClick={openProjectEditor} type="button">Edytuj projekt</button>}
            {editMode && workspace.permissions.manage_project && <button className="button button-primary" onClick={() => openFolderCreate(selectedFolderId)} type="button">+ Dodaj folder{selectedFolderId ? " podrzędny" : ""}</button>}
          </div>
        </div>
        {error && <p className="form-error" role="alert">{error}</p>}
        <section aria-label="Mapa i foldery projektu" className="project-map-canvas">
          <ProjectMapCanvas
            workspace={workspace}
            editMode={editMode}
            selectedFolderId={selectedFolderId}
            onSelectFolder={selectFolder}
            onOpenFolder={openFolder}
            onAddChild={openFolderCreate}
            onToggleTask={toggleMapTask}
            onNodeDragStop={savePositions}
          />
          {workspace.folders.length === 0 && (
            <div className="map-empty-hint">
              <span>Mapa projektu</span>
              <p>Dodaj pierwszy folder, aby rozwinąć mapę.</p>
            </div>
          )}
        </section>
        {selectedFolderId && workspace.folders.find((folder) => folder.id === selectedFolderId) && <div className="map-selection-actions"><span>Wybrano: {workspace.folders.find((folder) => folder.id === selectedFolderId)?.name}</span><button className="button button-quiet" onClick={() => setSelectedFolderId(null)} type="button">Zwiń zadania</button><button className="button button-secondary" onClick={() => openFolder(selectedFolderId)} type="button">Otwórz folder</button>{workspace.permissions.manage_project && <button className="button button-quiet" disabled={pending} onClick={() => void archiveFolder(workspace.folders.find((folder) => folder.id === selectedFolderId)!)} type="button">Archiwizuj teczkę</button>}</div>}
        <section className="project-folder-strip" aria-label="Foldery projektu">
          <div className="section-heading"><h2>Foldery</h2><span>{workspace.folders.length}</span>{workspace.permissions.manage_project && <button className="button button-quiet" disabled={pending} onClick={() => void toggleArchivedFolders()} type="button">{showArchivedFolders ? "Ukryj archiwalne" : "Pokaż archiwalne"}</button>}</div>
          {workspace.folders.length ? (
            <div className="folder-card-grid">
              {workspace.folders.map((folder, index) => (
                <article className="folder-summary-card" key={folder.id} style={{ "--folder-accent": folder.color } as CSSProperties}>
                  <Link href={`/app/projects/${projectId}/folders/${folder.id}`}>
                    <span className="folder-summary-mark" aria-hidden="true">▤</span>
                    <strong>{folder.name}</strong>
                    <span>{folder.progress_percent}% · {folder.tasks_completed}/{folder.tasks_total} zadań</span>
                    <span className="project-progress-track"><span style={{ width: `${folder.progress_percent}%` }} /></span>
                  </Link>
                  {workspace.permissions.manage_project && (
                    <div className="folder-order-actions" aria-label={`Kolejność folderu ${folder.name}`}>
                      <button aria-label={`Przenieś folder ${folder.name} wyżej`} className="button button-quiet" disabled={pending || index === 0} onClick={() => void moveFolder(folder.id, -1)} type="button">↑</button>
                      <button aria-label={`Przenieś folder ${folder.name} niżej`} className="button button-quiet" disabled={pending || index === workspace.folders.length - 1} onClick={() => void moveFolder(folder.id, 1)} type="button">↓</button>
                      <button className="button button-quiet" onClick={() => openFolderEditor(folder)} type="button">Edytuj</button>
                    </div>
                  )}
                </article>
              ))}
            </div>
          ) : (
            <div className="empty-card compact-empty"><p>Ten projekt nie ma jeszcze folderów.</p></div>
          )}
          {showArchivedFolders && <div className="archived-folder-list" aria-label="Zarchiwizowane teczki">
            <h3>Zarchiwizowane teczki</h3>
            {archivedFolders.length ? archivedFolders.filter((folder) => !archivedFolders.some((parent) => parent.id === folder.parent_folder_id)).map((folder) => <div className="archived-folder-row" key={folder.id}><span>{folder.name}</span><button className="button button-quiet" disabled={pending} onClick={() => void restoreFolder(folder)} type="button">Przywróć teczkę</button></div>) : <p>Brak zarchiwizowanych teczek.</p>}
          </div>}
        </section>
      </main>
      {projectModalOpen && <Modal title="Edytuj projekt" onClose={() => setProjectModalOpen(false)}><form className="form-stack" onSubmit={saveProject}>
        <label htmlFor="project-name">Nazwa projektu</label><input id="project-name" maxLength={160} onChange={(event) => setFormName(event.target.value)} required value={formName} />
        <label htmlFor="project-description">Opis</label><textarea id="project-description" maxLength={4000} onChange={(event) => setFormDescription(event.target.value)} rows={4} value={formDescription} />
        <div className="form-actions"><button className="button button-quiet" onClick={() => setProjectModalOpen(false)} type="button">Anuluj</button><button className="button button-primary" disabled={pending} type="submit">{pending ? "Zapisywanie…" : "Zapisz projekt"}</button></div>
      </form></Modal>}
      {folderModalOpen && <Modal title={editingFolderId ? "Edytuj folder" : parentFolderId ? "Nowy podfolder" : "Nowy folder"} onClose={() => setFolderModalOpen(false)}><form className="form-stack" onSubmit={saveFolder}>
        {!editingFolderId && <><label htmlFor="parent-folder">Folder nadrzędny</label><select id="parent-folder" onChange={(event) => setParentFolderId(event.target.value || null)} value={parentFolderId ?? ""}><option value="">Bez folderu nadrzędnego</option>{workspace.folders.map((folder) => <option key={folder.id} value={folder.id}>{"— ".repeat(folderDepth(folder, workspace.folders))}{folder.name}</option>)}</select></>}
        <label htmlFor="folder-name">Nazwa folderu</label><input id="folder-name" maxLength={160} onChange={(event) => setFormName(event.target.value)} required value={formName} />
        <label htmlFor="folder-description">Opis</label><textarea id="folder-description" maxLength={4000} onChange={(event) => setFormDescription(event.target.value)} rows={4} value={formDescription} />
        <FolderColorPicker onChange={setFormColor} value={formColor} />
        <div className="form-actions"><button className="button button-quiet" onClick={() => setFolderModalOpen(false)} type="button">Anuluj</button><button className="button button-primary" disabled={pending} type="submit">{pending ? "Zapisywanie…" : editingFolderId ? "Zapisz folder" : "Utwórz folder"}</button></div>
      </form></Modal>}
    </div>
  );
}
