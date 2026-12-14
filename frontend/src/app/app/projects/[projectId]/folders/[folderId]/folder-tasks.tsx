"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ChangeEvent, type CSSProperties, type FormEvent, useCallback, useEffect, useState } from "react";

import { AppNav, type AppUser } from "@/app/app-nav";
import { apiErrorMessage, apiRequest, apiUpload } from "@/lib/api";
import { notifyProjectTreeChanged } from "@/lib/project-tree-events";
import { Modal } from "@/components/modal";
import { FOLDER_COLORS, FolderColorPicker } from "@/components/folder-color-picker";
import FolderFiles from "./folder-files";
import FolderComponents from "./folder-components";
import FolderNotesLinks from "./folder-notes-links";

type Progress = { progress_percent: number; tasks_completed: number; tasks_total: number };
type Folder = { id: string; project_id: string; name: string; description: string; color: string; is_archived: boolean } & Progress;
type Task = { id: string; title: string; description: string; is_completed: boolean; is_archived: boolean };
type TaskFile = { id: string; original_name: string; description: string; detected_content_type: string; attachments: { task_id: string; task_title: string }[] };
type ProjectDetails = {
  project: { id: string; name: string; is_archived: boolean };
  folders: Folder[];
  permissions: { manage_project: boolean; edit_content: boolean };
};
type TaskResponse = { tasks: Task[] };

export default function FolderTasks({ projectId, folderId }: { projectId: string; folderId: string }) {
  const router = useRouter();
  const [user, setUser] = useState<AppUser | null>(null);
  const [project, setProject] = useState<ProjectDetails["project"] | null>(null);
  const [permissions, setPermissions] = useState<ProjectDetails["permissions"] | null>(null);
  const [folder, setFolder] = useState<Folder | null>(null);
  const [folders, setFolders] = useState<Folder[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [files, setFiles] = useState<TaskFile[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [editingTaskId, setEditingTaskId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [editingDescription, setEditingDescription] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [activeTab, setActiveTab] = useState<"tasks" | "components" | "files" | "notes">("tasks");
  const [addingTask, setAddingTask] = useState(false);
  const [editingFolder, setEditingFolder] = useState(false);
  const [folderName, setFolderName] = useState("");
  const [folderDescription, setFolderDescription] = useState("");
  const [folderColor, setFolderColor] = useState(FOLDER_COLORS[0].value);

  const load = useCallback(async () => {
    try {
      const [me, projectDetails, folderDetails, taskResult, fileResult] = await Promise.all([
        apiRequest<{ user: AppUser }>("/api/v1/auth/me/"),
        apiRequest<ProjectDetails>(`/api/v1/projects/${projectId}/`),
        apiRequest<{ folder: Folder }>(`/api/v1/projects/folders/${folderId}/`),
        apiRequest<TaskResponse>(
          `/api/v1/projects/folders/${folderId}/tasks/${showArchived ? "?include_archived=true" : ""}`,
        ),
        apiRequest<{ files: TaskFile[] }>(`/api/v1/folders/${folderId}/files/`),
      ]);
      if (folderDetails.folder.project_id !== projectId) {
        setError("Folder nie należy do tego projektu.");
        return;
      }
      setUser(me.user);
      setProject(projectDetails.project);
      setPermissions(projectDetails.permissions);
      setFolders(projectDetails.folders);
      setFolder(folderDetails.folder);
      setTasks(taskResult.tasks);
      setFiles(fileResult.files);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
      if (apiErrorMessage(requestError).toLowerCase().includes("zaloguj")) router.replace("/login");
    }
  }, [folderId, projectId, router, showArchived]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function createTask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setPending(true);
    try {
      await apiRequest(`/api/v1/projects/folders/${folderId}/tasks/`, {
        method: "POST",
        body: JSON.stringify({ title, description }),
      });
      setTitle("");
      setDescription("");
      setAddingTask(false);
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function attachFileToTask(fileId: string, taskId: string) {
    if (!taskId) return;
    setError("");
    try {
      await apiRequest(`/api/v1/files/${fileId}/attachments/`, { method: "POST", body: JSON.stringify({ task_id: taskId }) });
      await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
  }

  async function uploadTaskFile(event: ChangeEvent<HTMLInputElement>, taskId: string) {
    const file = event.target.files?.[0];
    if (!file) return;
    event.target.value = "";
    setError("");
    const formData = new FormData();
    formData.set("file", file);
    formData.set("description", `Załącznik do zadania: ${tasks.find((task) => task.id === taskId)?.title ?? ""}`);
    try {
      const uploaded = await apiUpload<{ id: string }>(`/api/v1/folders/${folderId}/files/`, formData, () => {});
      await apiRequest(`/api/v1/files/${uploaded.id}/attachments/`, { method: "POST", body: JSON.stringify({ task_id: taskId }) });
      await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
  }

  async function toggleComplete(task: Task) {
    setError("");
    try {
      await apiRequest(`/api/v1/projects/tasks/${task.id}/complete/`, {
        method: "POST",
        body: JSON.stringify({ completed: !task.is_completed }),
      });
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }

  async function saveTask(taskId: string) {
    setError("");
    setPending(true);
    try {
      await apiRequest(`/api/v1/projects/tasks/${taskId}/`, {
        method: "PATCH",
        body: JSON.stringify({ title: editingTitle, description: editingDescription }),
      });
      setEditingTaskId(null);
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  function openFolderEditor() {
    setFolderName(folder?.name ?? "");
    setFolderDescription(folder?.description ?? "");
    setFolderColor(folder?.color ?? FOLDER_COLORS[0].value);
    setEditingFolder(true);
  }

  async function saveFolder(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setPending(true); setError("");
    try {
      await apiRequest(`/api/v1/projects/folders/${folderId}/`, { method: "PATCH", body: JSON.stringify({ name: folderName, description: folderDescription, color: folderColor }) });
      notifyProjectTreeChanged(projectId);
      setEditingFolder(false); await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
    finally { setPending(false); }
  }

  async function setTaskArchived(task: Task, archived: boolean) {
    setError("");
    setPending(true);
    try {
      await apiRequest(`/api/v1/projects/tasks/${task.id}/archive/`, {
        method: "POST",
        body: JSON.stringify({ archived }),
      });
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function deleteTask(task: Task) {
    if (!window.confirm(`Usunąć zadanie „${task.title}”? Tej operacji nie można cofnąć.`)) return;
    setError("");
    setPending(true);
    try {
      await apiRequest(`/api/v1/projects/tasks/${task.id}/`, { method: "DELETE" });
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  if (!user || !project || !folder || !permissions) {
    return (
      <main className="app-loading" role={error ? undefined : "status"}>
        {error ? <div className="load-error-state"><p role="alert">{error}</p><Link className="button button-secondary" href={`/app/projects/${projectId}`}>Wróć do mapy projektu</Link></div> : "Ładowanie folderu…"}
      </main>
    );
  }

  return (
    <div className="app-page">
      <AppNav user={user} />
      <main className="content-wrap project-workspace-wrap">
        <nav aria-label="Okruszki nawigacyjne" className="breadcrumbs">
          <Link href="/app/projects">Projekty</Link><span aria-hidden="true">/</span>
          <Link href={`/app/projects/${projectId}`}>{project.name}</Link><span aria-hidden="true">/</span><span>{folder.name}</span>
        </nav>
        <div className="folder-workspace-layout">
          <section className="folder-task-content" style={{ "--folder-accent": folder.color } as CSSProperties}>
            <div className="page-heading folder-heading">
              <div><p className="eyebrow">Folder · {folder.progress_percent}% postępu</p><h1>{folder.name}</h1>{folder.description ? <details className="workspace-description"><summary>Opis folderu</summary><p>{folder.description}</p></details> : <p className="description-empty">Brak opisu folderu.</p>}</div>
              <div className="folder-heading-actions">
                {permissions.manage_project && <button className="button button-secondary" onClick={openFolderEditor} type="button">Edytuj folder</button>}
              </div>
            </div>
            {error && <p className="form-error" role="alert">{error}</p>}
            <div className="folder-tabs" role="tablist" aria-label="Zawartość folderu">
              <button className={activeTab === "tasks" ? "is-active" : ""} onClick={() => setActiveTab("tasks")} role="tab" aria-selected={activeTab === "tasks"} type="button">Zadania</button>
              <button className={activeTab === "components" ? "is-active" : ""} onClick={() => setActiveTab("components")} role="tab" aria-selected={activeTab === "components"} type="button">Komponenty</button>
              <button className={activeTab === "files" ? "is-active" : ""} onClick={() => setActiveTab("files")} role="tab" aria-selected={activeTab === "files"} type="button">Pliki</button>
              <button className={activeTab === "notes" ? "is-active" : ""} onClick={() => setActiveTab("notes")} role="tab" aria-selected={activeTab === "notes"} type="button">Notatki i linki</button>
            </div>
            {activeTab === "tasks" && <section className="task-panel">
              <div className="section-heading"><div><h2>Zadania</h2><p>{folder.tasks_completed} ukończonych z {folder.tasks_total} aktywnych</p></div>
                <label className="checkbox-line"><input checked={showArchived} onChange={(event) => setShowArchived(event.target.checked)} type="checkbox" />Pokaż zarchiwizowane</label>
              </div>
              {permissions.edit_content && !folder.is_archived && !project.is_archived && <button className="button button-primary" onClick={() => setAddingTask(true)} type="button">+ Dodaj zadanie</button>}
              {tasks.length ? (
                <div className="task-grid-scroll"><table className="task-grid">
                  <thead><tr><th scope="col">Temat zadania</th></tr></thead>
                  <tbody>{tasks.map((task) => {
                    const taskFiles = files.filter((file) => file.attachments.some((attachment) => attachment.task_id === task.id));
                    const unattachedFiles = files.filter((file) => !file.attachments.some((attachment) => attachment.task_id === task.id));
                    const canEditTask = permissions.edit_content && !task.is_archived && !folder.is_archived && !project.is_archived;
                    return <tr className={`${task.is_completed ? "is-complete" : ""}${task.is_archived ? " is-archived" : ""}`} key={task.id}>
                      <td className="task-grid-accordion-cell"><details className="task-accordion">
                        <summary><span className="task-accordion-title">{task.title}</span><span className="task-accordion-chevron" aria-hidden="true" /></summary>
                        <div className="task-accordion-content">
                          <label className="task-complete-control"><input aria-label={`${task.is_completed ? "Ponownie otwórz" : "Ukończ"} zadanie ${task.title}`} checked={task.is_completed} disabled={!permissions.edit_content || task.is_archived || folder.is_archived || project.is_archived} onChange={() => void toggleComplete(task)} type="checkbox" />{task.is_completed ? "Ukończone" : "Do zrobienia"}</label>
                          {task.description && <section className="task-description-block"><h3>Opis</h3><p>{task.description}</p></section>}
                          {task.is_archived && <span className="task-archived-label">Zarchiwizowane</span>}
                          <section className="task-attachments-block"><h3>Załączniki</h3>
                            {taskFiles.map((file) => <a className="task-file-link" href={`/api/v1/files/${file.id}/download/`} key={file.id}>📎 {file.original_name}</a>)}
                            {canEditTask && <div className="task-file-actions">
                              {unattachedFiles.length > 0 && <label className="task-file-select"><span className="visually-hidden">Przypnij plik do zadania {task.title}</span><select aria-label={`Przypnij plik do zadania ${task.title}`} defaultValue="" onChange={(event) => void attachFileToTask(event.target.value, task.id)}><option disabled value="">+ Plik z folderu</option>{unattachedFiles.map((file) => <option key={file.id} value={file.id}>{file.original_name}</option>)}</select></label>}
                              <label className="button button-quiet task-file-upload">+ Zdjęcie lub dokument<input accept="image/*,.pdf,.doc,.docx,.xls,.xlsx,.txt,.csv" onChange={(event) => void uploadTaskFile(event, task.id)} type="file" /></label>
                            </div>}
                          </section>
                          <div className="task-grid-actions">{canEditTask && editingTaskId !== task.id ? <>
                            <button className="button button-quiet" onClick={() => { setEditingTaskId(task.id); setEditingTitle(task.title); setEditingDescription(task.description); }} type="button">Edytuj</button>
                            <button className="button button-quiet" disabled={pending} onClick={() => void setTaskArchived(task, true)} type="button">Archiwizuj</button>
                            <button className="button button-danger-quiet" disabled={pending} onClick={() => void deleteTask(task)} type="button">Usuń</button>
                          </> : permissions.edit_content && task.is_archived && !folder.is_archived && !project.is_archived ? <button className="button button-quiet" disabled={pending} onClick={() => void setTaskArchived(task, false)} type="button">Przywróć</button> : null}</div>
                        </div>
                      </details></td>
                    </tr>;
                  })}</tbody>
                </table></div>
              ) : (
                <div className="empty-card compact-empty"><h3>Brak zadań</h3><p>Dodaj pierwsze zadanie. Pusty folder ma postęp 0%.</p></div>
              )}
            </section>}
            {activeTab === "components" && <FolderComponents folderId={folderId} editable={permissions.edit_content && !folder.is_archived && !project.is_archived} />}
            {activeTab === "files" && <FolderFiles folderId={folderId} folders={folders} editable={permissions.edit_content && !folder.is_archived && !project.is_archived} />}
            {activeTab === "notes" && <FolderNotesLinks folderId={folderId} editable={permissions.edit_content && !folder.is_archived && !project.is_archived} />}
          </section>
        </div>
      </main>
      {addingTask && <Modal title="Nowe zadanie" onClose={() => setAddingTask(false)}><form className="form-stack" onSubmit={createTask}>
        <label htmlFor="task-title">Nazwa zadania</label><input id="task-title" maxLength={240} onChange={(event) => setTitle(event.target.value)} placeholder="Nazwa zadania" required value={title} />
        <label htmlFor="task-description">Opis (opcjonalnie)</label><textarea id="task-description" maxLength={8000} onChange={(event) => setDescription(event.target.value)} placeholder="Krótki opis" rows={3} value={description} />
        <div className="form-actions"><button className="button button-quiet" onClick={() => setAddingTask(false)} type="button">Anuluj</button><button className="button button-primary" disabled={pending} type="submit">{pending ? "Dodawanie…" : "Dodaj zadanie"}</button></div>
      </form></Modal>}
      {editingTaskId && <Modal title="Edytuj zadanie" onClose={() => setEditingTaskId(null)}><form className="form-stack" onSubmit={(event) => { event.preventDefault(); void saveTask(editingTaskId); }}>
        <label htmlFor="editing-task-title">Nazwa zadania</label><input id="editing-task-title" maxLength={240} onChange={(event) => setEditingTitle(event.target.value)} required value={editingTitle} />
        <label htmlFor="editing-task-description">Opis</label><textarea id="editing-task-description" maxLength={8000} onChange={(event) => setEditingDescription(event.target.value)} rows={3} value={editingDescription} />
        <div className="form-actions"><button className="button button-quiet" onClick={() => setEditingTaskId(null)} type="button">Anuluj</button><button className="button button-primary" disabled={pending} type="submit">{pending ? "Zapisywanie…" : "Zapisz zadanie"}</button></div>
      </form></Modal>}
      {editingFolder && <Modal title="Edytuj folder" onClose={() => setEditingFolder(false)}><form className="form-stack" onSubmit={saveFolder}>
        <label htmlFor="editing-folder-name">Nazwa folderu</label><input id="editing-folder-name" maxLength={160} onChange={(event) => setFolderName(event.target.value)} required value={folderName} />
        <label htmlFor="editing-folder-description">Opis</label><textarea id="editing-folder-description" maxLength={4000} onChange={(event) => setFolderDescription(event.target.value)} rows={3} value={folderDescription} />
        <FolderColorPicker onChange={setFolderColor} value={folderColor} />
        <div className="form-actions"><button className="button button-quiet" onClick={() => setEditingFolder(false)} type="button">Anuluj</button><button className="button button-primary" disabled={pending} type="submit">{pending ? "Zapisywanie…" : "Zapisz folder"}</button></div>
      </form></Modal>}
    </div>
  );
}
