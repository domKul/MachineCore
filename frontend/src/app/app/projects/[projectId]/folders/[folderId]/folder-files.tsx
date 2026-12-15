"use client";

import { type ChangeEvent, type FormEvent, useCallback, useEffect, useState } from "react";

import { apiErrorMessage, apiRequest, apiUpload } from "@/lib/api";
import { Modal } from "@/components/modal";

type FileAsset = {
  id: string;
  original_name: string;
  description: string;
  detected_content_type: string;
  size_bytes: number;
  uploaded_by_name: string;
  uploaded_at: string;
  can_preview: boolean;
  attachments: { task_id: string; task_title: string }[];
};
type Task = { id: string; title: string; is_archived: boolean };
type Folder = { id: string; name: string };

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function FolderFiles({ folderId, folders, editable }: { folderId: string; folders: Folder[]; editable: boolean }) {
  const [files, setFiles] = useState<FileAsset[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [description, setDescription] = useState("");
  const [progress, setProgress] = useState<number | null>(null);
  const [previewId, setPreviewId] = useState<string | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [editingFile, setEditingFile] = useState<FileAsset | null>(null);
  const [editName, setEditName] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [fileResult, taskResult] = await Promise.all([
        apiRequest<{ files: FileAsset[] }>(`/api/v1/folders/${folderId}/files/`),
        apiRequest<{ tasks: Task[] }>(`/api/v1/projects/folders/${folderId}/tasks/`),
      ]);
      setFiles(fileResult.files);
      setTasks(taskResult.tasks.filter((task) => !task.is_archived));
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }, [folderId]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    await sendFile(file);
    event.target.value = "";
  }

  async function sendFile(file: File) {
    setError("");
    const formData = new FormData();
    formData.set("file", file);
    formData.set("description", description);
    setProgress(0);
    try {
      await apiUpload(`/api/v1/folders/${folderId}/files/`, formData, setProgress);
      setDescription("");
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setProgress(null);
    }
  }

  function rename(file: FileAsset) { setEditingFile(file); setEditName(file.original_name); setEditDescription(file.description); }

  async function saveFile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!editingFile) return;
    try {
      await apiRequest(`/api/v1/files/${editingFile.id}/`, { method: "PATCH", body: JSON.stringify({ name: editName.trim(), description: editDescription }) });
      setEditingFile(null);
      await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
  }

  async function remove(file: FileAsset) {
    if (!window.confirm(`Usunąć plik „${file.original_name}” z folderu?`)) return;
    try {
      await apiRequest(`/api/v1/files/${file.id}/`, { method: "DELETE" });
      if (previewId === file.id) setPreviewId(null);
      await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
  }

  async function move(file: FileAsset, destinationFolderId: string) {
    if (!destinationFolderId || destinationFolderId === folderId) return;
    try {
      await apiRequest(`/api/v1/files/${file.id}/move/`, { method: "POST", body: JSON.stringify({ folder_id: destinationFolderId }) });
      await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
  }

  async function attach(file: FileAsset, taskId: string) {
    if (!taskId) return;
    try {
      await apiRequest(`/api/v1/files/${file.id}/attachments/`, { method: "POST", body: JSON.stringify({ task_id: taskId }) });
      await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
  }

  async function detach(file: FileAsset, taskId: string) {
    try {
      await apiRequest(`/api/v1/files/${file.id}/attachments/${taskId}/`, { method: "DELETE" });
      await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
  }

  const previewed = files.find((file) => file.id === previewId);
  return (
    <section className="resource-panel" aria-labelledby="files-heading">
      <div className="section-heading"><div><h2 id="files-heading">Pliki</h2><p>{files.length} plików w folderze</p><p>Podgląd: PDF, DOCX, XLSX, TXT, CSV i obrazy.</p></div></div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {editable && <button className="button button-primary" onClick={() => setUploadOpen(true)} type="button">+ Dodaj plik</button>}
      {editable && uploadOpen && <Modal title="Dodaj plik" onClose={() => progress === null && setUploadOpen(false)}><div className="resource-create-card file-drop-zone" onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); const file = event.dataTransfer.files[0]; if (file) { void sendFile(file).then(() => setUploadOpen(false)); } }}>
        <label htmlFor="file-description">Opis pliku (opcjonalnie)</label>
        <input id="file-description" maxLength={4000} onChange={(event) => setDescription(event.target.value)} value={description} />
        <label className="button button-primary file-picker" htmlFor="file-input">Wybierz plik lub przeciągnij go tutaj</label>
        <input className="visually-hidden" disabled={progress !== null} id="file-input" onChange={(event) => { void upload(event).then(() => setUploadOpen(false)); }} type="file" />
        {progress !== null && <p role="status">Przesyłanie pliku: {progress}%</p>}
        <div className="form-actions"><button className="button button-quiet" disabled={progress !== null} onClick={() => setUploadOpen(false)} type="button">Zamknij</button></div>
      </div></Modal>}
      {previewed && <Modal title={`Podgląd: ${previewed.original_name}`} onClose={() => setPreviewId(null)} size="large">
        <iframe className="file-preview-frame" sandbox={previewed.detected_content_type === "application/pdf" ? undefined : ""} src={`/api/v1/files/${previewed.id}/preview/`} title={`Podgląd pliku ${previewed.original_name}`} />
        <div className="form-actions"><a className="button button-secondary" href={`/api/v1/files/${previewed.id}/download/`}>Pobierz oryginał</a></div>
      </Modal>}
      {files.length ? <ul className="file-list">{files.map((file) => <li className="file-row" key={file.id}>
        <div className="file-copy"><strong>{file.original_name}</strong><p>{file.description || file.detected_content_type} · {formatBytes(file.size_bytes)}</p>
          <small>{file.uploaded_by_name} · {new Date(file.uploaded_at).toLocaleString("pl-PL", { timeZone: "Europe/Warsaw" })}</small>
          {file.attachments.map((attachment) => <small className="file-attachment-tag" key={attachment.task_id}>Zadanie: {attachment.task_title}{editable && <button aria-label={`Odłącz od zadania ${attachment.task_title}`} onClick={() => void detach(file, attachment.task_id)} type="button">×</button>}</small>)}
        </div>
        <div className="file-actions">
          {file.can_preview && <button className="button button-quiet" onClick={() => setPreviewId(file.id)} type="button">Podgląd</button>}
          <a className="button button-secondary" href={`/api/v1/files/${file.id}/download/`}>Pobierz</a>
          {editable && tasks.length > 0 && file.attachments.length === 0 && <label className="file-attach-select">Przypnij do zadania<select aria-label={`Przypnij plik ${file.original_name} do zadania`} defaultValue="" onChange={(event) => void attach(file, event.target.value)}><option disabled value="">Wybierz zadanie</option>{tasks.map((task) => <option key={task.id} value={task.id}>{task.title}</option>)}</select></label>}
          {editable && folders.length > 1 && <label className="file-attach-select">Przenieś do<select aria-label={`Przenieś plik ${file.original_name}`} defaultValue="" onChange={(event) => void move(file, event.target.value)}><option disabled value="">Wybierz folder</option>{folders.filter((folder) => folder.id !== folderId).map((folder) => <option key={folder.id} value={folder.id}>{folder.name}</option>)}</select></label>}
          {editable && <button className="button button-quiet" onClick={() => void rename(file)} type="button">Edytuj</button>}
          {editable && <button className="button button-danger-quiet" onClick={() => void remove(file)} type="button">Usuń</button>}
        </div>
      </li>)}</ul> : <div className="empty-card compact-empty"><h3>Brak plików</h3><p>Dodaj dokumentację, obrazy lub inne pliki projektu.</p></div>}
      {editingFile && <Modal title="Edytuj plik" onClose={() => setEditingFile(null)}><form className="form-stack" onSubmit={saveFile}><label htmlFor="edit-file-name">Nazwa pliku</label><input id="edit-file-name" maxLength={255} onChange={(event) => setEditName(event.target.value)} required value={editName} /><label htmlFor="edit-file-description">Opis</label><textarea id="edit-file-description" maxLength={4000} onChange={(event) => setEditDescription(event.target.value)} rows={3} value={editDescription} /><div className="form-actions"><button className="button button-quiet" onClick={() => setEditingFile(null)} type="button">Anuluj</button><button className="button button-primary" type="submit">Zapisz</button></div></form></Modal>}
      <p className="file-storage-note">Usunięte pliki pozostają w prywatnym magazynie do ustalenia polityki retencji.</p>
    </section>
  );
}
