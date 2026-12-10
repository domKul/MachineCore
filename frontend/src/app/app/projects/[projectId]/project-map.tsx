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

type Progress = { progress_percent: number; tasks_completed: number; tasks_total: number };
type Folder = {
  id: string;
  project_id: string;
  name: string;
  description: string;
  color: string;
  sort_order: number;
  is_archived: boolean;
  parent_folder_id: string | null;
} & Progress;
type SavedPosition = { node_kind: "project" | "folder"; node_id: string; x: number; y: number };
type Project = { id: string; name: string; description: string; is_archived: boolean };
type QuickTask = { id: string; title: string; is_completed: boolean; is_archived: boolean };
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
  onOpen: () => void;
  onAddChild: () => void;
  canAddChild: boolean;
  editMode: boolean;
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
  onShowFolderTasks,
  onAddChild,
  onNodeDragStop,
}: {
  workspace: Workspace;
  editMode: boolean;
  selectedFolderId: string | null;
  onSelectFolder: (folderId: string | null) => void;
  onOpenFolder: (folderId: string) => void;
  onShowFolderTasks: (folderId: string) => void;
  onAddChild: (parentId: string | null) => void;
  onNodeDragStop: (event: unknown, node: FlowNode, allNodes: FlowNode[]) => void;
}) {
  const [nodes, setNodes, onNodesChange] = useNodesState<FlowNode>([]);
  const [miniMapOpen, setMiniMapOpen] = useState(false);
  const positions = useMemo(() => new Map(
    workspace.map_positions.map((position) => [`${position.node_kind}:${position.node_id}`, position]),
  ), [workspace.map_positions]);

  useEffect(() => {
    const projectPosition = positions.get(`project:${workspace.project.id}`);
    const nextNodes: FlowNode[] = [{
      id: workspace.project.id,
      type: "project",
      position: { x: projectPosition?.x ?? 0, y: projectPosition?.y ?? 0 },
      data: { kind: "project", title: workspace.project.name, description: workspace.project.description, progress: workspace.progress },
      draggable: workspace.permissions.edit_content,
    }];
    workspace.folders.forEach((folder, index) => {
      const position = positions.get(`folder:${folder.id}`);
      const angle = -Math.PI / 2 + Math.PI * (3 - Math.sqrt(5)) * index;
      const radius = 360 * Math.sqrt(index + 1);
      const parentPosition = folder.parent_folder_id ? positions.get(`folder:${folder.parent_folder_id}`) : undefined;
      nextNodes.push({
        id: folder.id,
        type: "folder",
        position: position
          ? { x: position.x, y: position.y }
          : parentPosition
            ? { x: parentPosition.x + 350, y: parentPosition.y }
            : { x: radius * Math.cos(angle), y: radius * Math.sin(angle) },
        data: {
          kind: "folder",
          title: folder.name,
          description: folder.description,
          color: folder.color,
          progress: folder,
          onOpen: () => onOpenFolder(folder.id),
          onAddChild: () => onAddChild(folder.id),
          canAddChild: workspace.permissions.manage_project,
          editMode: false,
        },
        draggable: workspace.permissions.edit_content,
      });
    });
    setNodes(nextNodes);
  }, [onAddChild, onOpenFolder, positions, setNodes, workspace]);

  useEffect(() => {
    setNodes((current) => current.map((node) => {
      if (node.type !== "folder" || node.data.kind !== "folder") return node;
      const selected = editMode && node.id === selectedFolderId;
      if (node.selected === selected && node.data.editMode === editMode) return node;
      return { ...node, selected, data: { ...node.data, editMode } };
    }));
  }, [editMode, selectedFolderId, setNodes]);

  const edges = useMemo<Edge[]>(() => workspace.folders.map((folder) => {
    const position = positions.get(`folder:${folder.id}`);
    const parentId = folder.parent_folder_id ?? workspace.project.id;
    const sourcePosition = positions.get(`${folder.parent_folder_id ? "folder" : "project"}:${parentId}`);
    const x = (position?.x ?? 0) - (sourcePosition?.x ?? 0);
    const y = (position?.y ?? -1) - (sourcePosition?.y ?? 0);
    const horizontal = Math.abs(x) > Math.abs(y);
    const sourceSide = horizontal ? (x >= 0 ? "right" : "left") : (y >= 0 ? "bottom" : "top");
    const targetSide = sourceSide === "right" ? "left" : sourceSide === "left" ? "right" : sourceSide === "bottom" ? "top" : "bottom";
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
  }), [positions, workspace.folders, workspace.project.id]);

  const handleNodeClick = useCallback((_event: unknown, node: FlowNode) => {
    if (node.type === "folder" && !editMode) onShowFolderTasks(node.id);
    else onSelectFolder(node.type === "folder" ? node.id : null);
  }, [editMode, onSelectFolder, onShowFolderTasks]);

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
  const [quickActionFolderId, setQuickActionFolderId] = useState<string | null>(null);
  const [quickTasks, setQuickTasks] = useState<QuickTask[]>([]);
  const [quickTasksLoading, setQuickTasksLoading] = useState(false);
  const [quickTaskError, setQuickTaskError] = useState("");
  const [updatingQuickTaskIds, setUpdatingQuickTaskIds] = useState<string[]>([]);
  const [editMode, setEditMode] = useState(false);
  const [projectModalOpen, setProjectModalOpen] = useState(false);
  const [folderModalOpen, setFolderModalOpen] = useState(false);
  const [editingFolderId, setEditingFolderId] = useState<string | null>(null);
  const [formName, setFormName] = useState("");
  const [formDescription, setFormDescription] = useState("");
  const [parentFolderId, setParentFolderId] = useState<string | null>(null);
  const [formColor, setFormColor] = useState(FOLDER_COLORS[0].value);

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

  useEffect(() => {
    if (!quickActionFolderId) return;
    let cancelled = false;
    apiRequest<{ tasks: QuickTask[] }>(`/api/v1/projects/folders/${quickActionFolderId}/tasks/`)
      .then((result) => { if (!cancelled) setQuickTasks(result.tasks); })
      .catch((requestError) => { if (!cancelled) setQuickTaskError(apiErrorMessage(requestError)); })
      .finally(() => { if (!cancelled) setQuickTasksLoading(false); });
    return () => { cancelled = true; };
  }, [quickActionFolderId]);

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

  const showFolderTasks = useCallback((folderId: string) => {
    setQuickTasks([]);
    setQuickTaskError("");
    setQuickTasksLoading(true);
    setQuickActionFolderId(folderId);
  }, []);

  async function toggleQuickTask(task: QuickTask) {
    if (!workspace?.permissions.edit_content || task.is_archived || updatingQuickTaskIds.includes(task.id)) return;
    setUpdatingQuickTaskIds((current) => [...current, task.id]);
    setQuickTaskError("");
    try {
      const updated = await apiRequest<QuickTask>(`/api/v1/projects/tasks/${task.id}/complete/`, {
        method: "POST",
        body: JSON.stringify({ completed: !task.is_completed }),
      });
      setQuickTasks((current) => current.map((item) => item.id === task.id ? updated : item));
      await load();
    } catch (requestError) {
      setQuickTaskError(apiErrorMessage(requestError));
    } finally {
      setUpdatingQuickTaskIds((current) => current.filter((id) => id !== task.id));
    }
  }

  const selectFolder = useCallback((folderId: string | null) => setSelectedFolderId(folderId), []);

  const savePositions = useCallback(async (_event: unknown, _node: FlowNode, allNodes: FlowNode[]) => {
    if (!workspace?.permissions.edit_content) return;
    setPending(true);
    setMapSaveState("saving");
    setError("");
    try {
      await apiRequest(`/api/v1/projects/${projectId}/map-layout/`, {
        method: "PUT",
        body: JSON.stringify({
          positions: allNodes.map((node) => ({
            node_kind: node.type,
            node_id: node.id,
            x: node.position.x,
            y: node.position.y,
          })),
        }),
      });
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
            onShowFolderTasks={showFolderTasks}
            onAddChild={openFolderCreate}
            onNodeDragStop={savePositions}
          />
          {workspace.folders.length === 0 && (
            <div className="map-empty-hint">
              <span>Mapa projektu</span>
              <p>Dodaj pierwszy folder, aby rozwinąć mapę.</p>
            </div>
          )}
        </section>
        {selectedFolderId && <div className="map-selection-actions"><span>Wybrano: {workspace.folders.find((folder) => folder.id === selectedFolderId)?.name}</span><button className="button button-quiet" onClick={() => setSelectedFolderId(null)} type="button">Wyczyść wybór</button><button className="button button-secondary" onClick={() => openFolder(selectedFolderId)} type="button">Otwórz folder</button></div>}
        <section className="project-folder-strip" aria-label="Foldery projektu">
          <div className="section-heading"><h2>Foldery</h2><span>{workspace.folders.length}</span></div>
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
        </section>
      </main>
      {quickActionFolderId && (() => {
        const folder = workspace.folders.find((item) => item.id === quickActionFolderId);
        if (!folder) return null;
        const canCompleteTasks = workspace.permissions.edit_content && !workspace.project.is_archived;
        return <Modal
          title={folder.name}
          description="Zatwierdź ukończenie zadania tutaj albo otwórz folder, aby przejść do pełnej listy."
          onClose={() => setQuickActionFolderId(null)}
        >
          {quickTaskError && <p className="form-error" role="alert">{quickTaskError}</p>}
          {quickTasksLoading ? <p role="status">Ładowanie zadań…</p> : quickTasks.length ? (
            <ul aria-label={`Zadania folderu ${folder.name}`} className="map-folder-task-list">
              {quickTasks.filter((task) => !task.is_archived).map((task) => (
                <li className={task.is_completed ? "is-complete" : ""} key={task.id}>
                  <span>{task.title}</span>
                  <label>
                    <input
                      aria-label={`${task.is_completed ? "Cofnij zatwierdzenie" : "Zatwierdź"} zadanie ${task.title}`}
                      checked={task.is_completed}
                      disabled={!canCompleteTasks || updatingQuickTaskIds.includes(task.id)}
                      onChange={() => void toggleQuickTask(task)}
                      type="checkbox"
                    />
                    {task.is_completed ? "Zatwierdzone" : "Zatwierdź"}
                  </label>
                </li>
              ))}
            </ul>
          ) : <div className="empty-card compact-empty"><p>{quickTasks.length ? "Brak aktywnych zadań." : "Ten folder nie ma jeszcze zadań."}</p></div>}
          <div className="form-actions">
            <button className="button button-quiet" onClick={() => setQuickActionFolderId(null)} type="button">Zamknij</button>
            <button className="button button-primary" onClick={() => openFolder(quickActionFolderId)} type="button">Otwórz folder i zadania</button>
          </div>
        </Modal>;
      })()}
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
