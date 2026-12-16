"use client";

import { type FormEvent, useCallback, useState } from "react";
import { useRouter } from "next/navigation";

import { Modal } from "@/components/modal";
import { FOLDER_COLORS, FolderColorPicker } from "@/components/folder-color-picker";
import { apiErrorMessage, apiRequest } from "@/lib/api";
import { notifyProjectsChanged } from "@/lib/project-tree-events";

type FolderDraft = { key: number; parentKey: number | null; name: string; description: string; color: string };

export function ProjectCreateModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const router = useRouter();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [folders, setFolders] = useState<FolderDraft[]>([]);
  const [nextKey, setNextKey] = useState(0);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const close = useCallback(() => {
    if (pending) return;
    setError("");
    setName("");
    setDescription("");
    setFolders([]);
    onClose();
  }, [onClose, pending]);

  if (!open) return null;

  function addFolder() {
    setFolders((current) => [...current, { key: nextKey, parentKey: null, name: "", description: "", color: FOLDER_COLORS[current.length % FOLDER_COLORS.length].value }]);
    setNextKey((current) => current + 1);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError("");
    try {
      const result = await apiRequest<{ project: { id: string } }>("/api/v1/projects/", {
        method: "POST",
        body: JSON.stringify({
          name,
          description,
          folders: folders.map(({ key, parentKey, name: folderName, description: folderDescription, color }) => ({
            key,
            parent_key: parentKey,
            name: folderName,
            description: folderDescription,
            color,
          })),
        }),
      });
      notifyProjectsChanged();
      onClose();
      router.push(`/app/projects/${result.project.id}`);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  return (
    <Modal
      description="Utwórz projekt i opcjonalnie dodaj jego pierwsze foldery."
      onClose={close}
      size="large"
      title="Nowy projekt"
    >
      <form className="form-stack" onSubmit={submit}>
        {error && <p className="form-error" role="alert">{error}</p>}
        <label htmlFor="new-project-name">Nazwa projektu</label>
        <input autoFocus id="new-project-name" maxLength={200} onChange={(event) => setName(event.target.value)} required value={name} />
        <label htmlFor="new-project-description">Opis <span className="optional">(opcjonalnie)</span></label>
        <textarea id="new-project-description" maxLength={8000} onChange={(event) => setDescription(event.target.value)} rows={3} value={description} />
        <div className="modal-subsection-heading">
          <div><h3>Foldery początkowe</h3><p>Możesz dodać foldery teraz albo później.</p></div>
          <button className="button button-secondary" onClick={addFolder} type="button">+ Dodaj folder</button>
        </div>
        {folders.map((folder, index) => (
          <fieldset className="folder-draft" key={folder.key}>
            <legend>Folder {index + 1}</legend>
            <label htmlFor={`new-folder-${folder.key}`}>Nazwa</label>
            <input id={`new-folder-${folder.key}`} maxLength={200} onChange={(event) => setFolders((current) => current.map((item) => item.key === folder.key ? { ...item, name: event.target.value } : item))} required value={folder.name} />
            <label htmlFor={`new-folder-description-${folder.key}`}>Opis <span className="optional">(opcjonalnie)</span></label>
            <textarea id={`new-folder-description-${folder.key}`} maxLength={4000} onChange={(event) => setFolders((current) => current.map((item) => item.key === folder.key ? { ...item, description: event.target.value } : item))} rows={2} value={folder.description} />
            <FolderColorPicker onChange={(color) => setFolders((current) => current.map((item) => item.key === folder.key ? { ...item, color } : item))} value={folder.color} />
            <label htmlFor={`new-folder-parent-${folder.key}`}>Folder nadrzędny</label>
            <select id={`new-folder-parent-${folder.key}`} onChange={(event) => setFolders((current) => current.map((item) => item.key === folder.key ? { ...item, parentKey: event.target.value ? Number(event.target.value) : null } : item))} value={folder.parentKey ?? ""}>
              <option value="">Bez folderu nadrzędnego</option>
              {folders.filter((candidate) => candidate.key < folder.key).map((candidate) => <option key={candidate.key} value={candidate.key}>— {candidate.name || "Folder " + (folders.indexOf(candidate) + 1)}</option>)}
            </select>
            <button className="subtle-link" onClick={() => setFolders((current) => current.filter((item) => item.key !== folder.key).map((item) => item.parentKey === folder.key ? { ...item, parentKey: null } : item))} type="button">Usuń folder</button>
          </fieldset>
        ))}
        <div className="form-actions">
          <button className="button button-quiet" disabled={pending} onClick={close} type="button">Anuluj</button>
          <button className="button button-primary" disabled={pending} type="submit">{pending ? "Tworzenie…" : "Utwórz projekt"}</button>
        </div>
      </form>
    </Modal>
  );
}
