"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

import { apiRequest, ApiError } from "@/lib/api";

type Organization = { id: string; name: string; is_current: boolean; role: string };
type Session = { user: { first_name: string; email: string }; organizations: Organization[] };
type Project = {
  id: string;
  code: string;
  name: string;
  description: string;
  customer_name: string;
  status: string;
  start_date: string | null;
  due_date: string | null;
  budget: string | null;
  budget_currency: string;
  version: number;
};
type MachineNode = {
  id: string;
  parent_id: string | null;
  kind: string;
  name: string;
  technical_tag: string;
  quantity: string;
  unit: string;
  sort_order: number;
};
type ProjectMember = { id: string; user_id: number; email: string; first_name: string; last_name: string; role: string; is_active: boolean };
type OrganizationMember = { id: string; user_id: number; email: string; first_name: string; last_name: string; is_active: boolean; role: string };
type NodeTemplate = { id: string; name: string; node_count: number; version: number; root_kind: string };

const kindLabels: Record<string, string> = {
  machine: "Maszyna",
  assembly: "Zespół",
  subassembly: "Podzespół",
  component: "Komponent",
};
const statusLabels: Record<string, string> = {
  draft: "Szkic",
  active: "W realizacji",
  on_hold: "Wstrzymany",
  completed: "Zakończony",
  cancelled: "Anulowany",
};
const compatibleParents: Record<string, string[]> = {
  machine: [],
  assembly: ["machine"],
  subassembly: ["assembly", "subassembly"],
  component: ["subassembly"],
};

export default function ProjectWorkspace({ projectId }: { projectId: string }) {
  const router = useRouter();
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [userEmail, setUserEmail] = useState("");
  const [project, setProject] = useState<Project | null>(null);
  const [nodes, setNodes] = useState<MachineNode[]>([]);
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [organizationMembers, setOrganizationMembers] = useState<OrganizationMember[]>([]);
  const [templates, setTemplates] = useState<NodeTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [nodeKind, setNodeKind] = useState("machine");
  const [nodeParent, setNodeParent] = useState("");
  const [nodeName, setNodeName] = useState("");
  const [nodeTag, setNodeTag] = useState("");
  const [nodeQuantity, setNodeQuantity] = useState("1");
  const [nodeUnit, setNodeUnit] = useState("");
  const [templateName, setTemplateName] = useState("");
  const [templateNode, setTemplateNode] = useState("");
  const [applyTemplateId, setApplyTemplateId] = useState("");
  const [applyParentId, setApplyParentId] = useState("");
  const [moveParents, setMoveParents] = useState<Record<string, string>>({});
  const [memberUserId, setMemberUserId] = useState("");
  const [memberRole, setMemberRole] = useState("engineer");

  const baseUrl = organization
    ? `/api/v1/organizations/${organization.id}/projects/${projectId}`
    : "";

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const current = await apiRequest<Session>("/api/v1/auth/session/");
      const active = current.organizations.find((item) => item.is_current);
      if (!active) {
        router.replace("/");
        return;
      }
      setOrganization(active);
      setUserEmail(current.user.email);
      const prefix = `/api/v1/organizations/${active.id}/projects/${projectId}`;
      const [projectRow, nodeRows, memberRows, templateRows] = await Promise.all([
        apiRequest<Project>(`${prefix}/`),
        apiRequest<MachineNode[]>(`${prefix}/nodes/`),
        apiRequest<ProjectMember[]>(`${prefix}/members/`),
        apiRequest<NodeTemplate[]>(`${prefix}/node-templates/`),
      ]);
      const currentRole = memberRows.find((member) => member.email === current.user.email && member.is_active)?.role;
      const canListCandidates = ["owner", "admin", "project_manager"].includes(active.role) || currentRole === "manager";
      const organizationMemberRows = canListCandidates
        ? await apiRequest<OrganizationMember[]>(`${prefix}/members/available/`)
        : [];
      setProject(projectRow);
      setNodes(nodeRows);
      setMembers(memberRows);
      setOrganizationMembers(organizationMemberRows);
      setTemplates(templateRows);
      setApplyTemplateId((selected) => templateRows.some((template) => template.id === selected) ? selected : templateRows[0]?.id ?? "");
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 401) {
        router.replace("/login");
        return;
      }
      if (caught instanceof ApiError && caught.status === 404) {
        router.replace("/");
        return;
      }
      setError(caught instanceof Error ? caught.message : "Nie udało się pobrać projektu.");
    } finally {
      setLoading(false);
    }
  }, [projectId, router]);

  useEffect(() => {
    void Promise.resolve().then(loadWorkspace);
  }, [loadWorkspace]);

  const childrenByParent = useMemo(() => {
    const grouped = new Map<string | null, MachineNode[]>();
    for (const node of nodes) {
      const group = grouped.get(node.parent_id) ?? [];
      group.push(node);
      grouped.set(node.parent_id, group);
    }
    return grouped;
  }, [nodes]);

  const compatibleNodeParents = (kind: string, nodeId?: string) =>
    nodes.filter((node) => node.id !== nodeId && compatibleParents[kind]?.includes(node.kind));
  const selectedTemplate = templates.find((template) => template.id === applyTemplateId);
  const compatibleTemplateParents = selectedTemplate?.root_kind === "machine"
    ? []
    : nodes.filter((node) => compatibleParents[selectedTemplate?.root_kind ?? ""]?.includes(node.kind));

  async function createNode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!baseUrl) return;
    setSaving(true);
    setError("");
    try {
      await apiRequest<MachineNode>(`${baseUrl}/nodes/`, {
        method: "POST",
        body: JSON.stringify({
          kind: nodeKind,
          name: nodeName,
          parent_id: nodeParent || null,
          technical_tag: nodeTag,
          quantity: nodeQuantity,
          unit: nodeUnit,
        }),
      });
      setNodeName("");
      setNodeTag("");
      setNodeQuantity("1");
      setNodeUnit("");
      setNotice("Dodano element struktury.");
      await loadWorkspace();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się dodać elementu.");
    } finally {
      setSaving(false);
    }
  }

  async function moveNode(node: MachineNode) {
    if (!baseUrl) return;
    setError("");
    try {
      await apiRequest<MachineNode>(`${baseUrl}/nodes/${node.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ parent_id: moveParents[node.id] || null }),
      });
      setNotice("Przeniesiono element.");
      await loadWorkspace();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się przenieść elementu.");
    }
  }

  async function archiveNode(node: MachineNode) {
    if (!baseUrl) return;
    if (!window.confirm(`Zarchiwizować „${node.name}” wraz z elementami podrzędnymi?`)) return;
    setError("");
    try {
      const result = await apiRequest<{ archived_count: number }>(
        `${baseUrl}/nodes/${node.id}/archive/`,
        { method: "POST", body: "{}" },
      );
      setNotice(`Zarchiwizowano elementów: ${result.archived_count}.`);
      await loadWorkspace();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się zarchiwizować elementu.");
    }
  }

  async function addProjectMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!baseUrl || !memberUserId) return;
    setError("");
    try {
      await apiRequest<ProjectMember>(`${baseUrl}/members/`, {
        method: "POST",
        body: JSON.stringify({ user_id: Number(memberUserId), role: memberRole }),
      });
      setMemberUserId("");
      setNotice("Przypisano osobę do projektu.");
      await loadWorkspace();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się przypisać osoby.");
    }
  }

  async function removeProjectMember(member: ProjectMember) {
    if (!baseUrl) return;
    try {
      await apiRequest(`${baseUrl}/members/${member.id}/`, { method: "DELETE" });
      setNotice("Usunięto przypisanie do projektu.");
      await loadWorkspace();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się usunąć przypisania.");
    }
  }

  async function createTemplate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!baseUrl) return;
    setError("");
    try {
      await apiRequest<NodeTemplate>(`${baseUrl}/node-templates/`, {
        method: "POST",
        body: JSON.stringify({ node_id: templateNode, name: templateName }),
      });
      setTemplateName("");
      setNotice("Zapisano wzorzec struktury dla organizacji.");
      await loadWorkspace();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się zapisać wzorca.");
    }
  }

  async function applyTemplate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!baseUrl || !applyTemplateId) return;
    setError("");
    try {
      const created = await apiRequest<MachineNode[]>(
        `${baseUrl}/node-templates/${applyTemplateId}/apply/`,
        { method: "POST", body: JSON.stringify({ parent_id: applyParentId || null }) },
      );
      setNotice(`Dodano ze wzorca ${created.length} elementów.`);
      await loadWorkspace();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się zastosować wzorca.");
    }
  }

  async function updateProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!baseUrl || !project) return;
    const formData = new FormData(event.currentTarget);
    setError("");
    try {
      const updated = await apiRequest<Project>(`${baseUrl}/`, {
        method: "PATCH",
        body: JSON.stringify({
          expected_version: project.version,
          name: formData.get("name"),
          description: formData.get("description"),
          customer_name: formData.get("customer_name"),
          status: formData.get("status"),
          start_date: formData.get("start_date") || null,
          due_date: formData.get("due_date") || null,
          budget: formData.get("budget") || null,
          budget_currency: formData.get("budget_currency"),
        }),
      });
      setProject(updated);
      setNotice("Zapisano dane projektu.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się zapisać projektu.");
    }
  }

  async function archiveProject() {
    if (!baseUrl || !project) return;
    if (!window.confirm(`Zarchiwizować projekt ${project.code}?`)) return;
    try {
      await apiRequest(`${baseUrl}/archive/`, {
        method: "POST",
        body: JSON.stringify({ expected_version: project.version }),
      });
      router.replace("/");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się zarchiwizować projektu.");
    }
  }

  function renderBranch(parentId: string | null, depth = 0): ReactNode {
    return (childrenByParent.get(parentId) ?? []).map((node) => (
      <article className="machine-node" key={node.id} style={{ marginLeft: `${Math.min(depth, 8) * 18}px` }}>
        <div className="machine-node-main">
          <span className={`machine-node-icon machine-node-${node.kind}`} aria-hidden="true">{node.kind === "machine" ? "▣" : node.kind === "component" ? "◇" : "⌁"}</span>
          <span className="machine-node-copy"><strong>{node.name}</strong><small>{kindLabels[node.kind]}{node.technical_tag ? ` · ${node.technical_tag}` : ""} · {node.quantity} {node.unit}</small></span>
          {canEdit && node.kind !== "machine" && <div className="machine-node-actions">
            <label className="sr-only" htmlFor={`move-${node.id}`}>Nowy element nadrzędny</label>
            <select id={`move-${node.id}`} value={moveParents[node.id] ?? node.parent_id ?? ""} onChange={(event) => setMoveParents((current) => ({ ...current, [node.id]: event.target.value }))}>
              <option value="" disabled>Wybierz element nadrzędny</option>
              {compatibleNodeParents(node.kind, node.id).map((parent) => <option value={parent.id} key={parent.id}>{kindLabels[parent.kind]} · {parent.name}</option>)}
            </select>
            <button type="button" className="text-button" onClick={() => void moveNode(node)}>Przenieś</button>
            <button type="button" className="text-button text-button-danger" onClick={() => void archiveNode(node)}>Archiwizuj</button>
          </div>}
          {canEdit && node.kind === "machine" && <button type="button" className="text-button text-button-danger" onClick={() => void archiveNode(node)}>Archiwizuj</button>}
        </div>
        {renderBranch(node.id, depth + 1)}
      </article>
    ));
  }

  if (loading && !project) return <main className="app-shell"><div className="loading-card">Ładowanie projektu…</div></main>;
  if (!project || !organization) return <main className="app-shell"><div className="loading-card">{error || "Nie znaleziono projektu."}</div></main>;

  const currentProjectRole = members.find((member) => member.email === userEmail && member.is_active)?.role;
  const canEdit = ["owner", "admin", "project_manager"].includes(organization.role)
    || currentProjectRole === "manager"
    || currentProjectRole === "engineer";
  const canManageProject = ["owner", "admin", "project_manager"].includes(organization.role)
    || currentProjectRole === "manager";
  const canManageMembers = ["owner", "admin", "project_manager"].includes(organization.role)
    || currentProjectRole === "manager";
  const assignedUserIds = new Set(members.filter((member) => member.is_active).map((member) => member.email));
  const availableMembers = organizationMembers.filter((member) =>
    member.is_active && !assignedUserIds.has(member.email),
  );

  return (
    <main className="app-shell">
      <header className="topbar project-topbar">
        <Link className="brand" href="/"><span className="brand-mark" aria-hidden="true">M</span><span>MachineCore</span></Link>
        <div className="account-bar"><Link className="back-link" href="/">← Organizacje i projekty</Link><span>{organization.name}</span></div>
      </header>
      <div className="project-workspace">
        <div className="project-page-heading">
          <div><p className="eyebrow">Projekt · {project.code}</p><h1>{project.name}</h1><p className="intro">{project.customer_name || "Brak przypisanego klienta"} · {statusLabels[project.status] ?? project.status}</p></div>
          <div className="project-page-actions"><span className="count-chip">Wersja {project.version}</span>{canManageProject && <button className="button button-quiet" type="button" onClick={() => void archiveProject()}>Archiwizuj projekt</button>}</div>
        </div>
        {error && <p className="notice notice-error" role="alert">{error}</p>}
        {notice && <p className="notice notice-success" role="status">{notice}</p>}

        <section className="project-summary-grid" aria-label="Podsumowanie projektu">
          <div className="project-summary-card"><small>Klient</small><strong>{project.customer_name || "Nie przypisano"}</strong></div>
          <div className="project-summary-card"><small>Termin</small><strong>{project.due_date ? new Date(`${project.due_date}T12:00:00`).toLocaleDateString("pl-PL") : "Nie ustalono"}</strong></div>
          <div className="project-summary-card"><small>Budżet</small><strong>{project.budget ? `${Number(project.budget).toLocaleString("pl-PL", { minimumFractionDigits: 2 })} ${project.budget_currency}` : "Nie ustalono"}</strong></div>
          <div className="project-summary-card"><small>Osoby w projekcie</small><strong>{members.filter((member) => member.is_active).length}</strong></div>
        </section>

        <div className="project-content-grid">
          <section className="panel project-structure-panel" aria-labelledby="structure-title">
            <div className="panel-heading"><div><p className="eyebrow">Inżynieria</p><h2 id="structure-title">Struktura maszyny</h2></div><span className="count-chip">{nodes.length} elementów</span></div>
            <div className="machine-tree">
              {renderBranch(null)}
              {nodes.length === 0 && <div className="empty-card"><strong>Struktura jest pusta</strong><p>Dodaj maszynę, aby rozpocząć budowę hierarchii.</p></div>}
            </div>
            {canEdit && <form className="machine-form" onSubmit={createNode}>
              <h3>Dodaj element</h3>
              <div className="machine-form-grid">
                <label>Typ<select value={nodeKind} onChange={(event) => { setNodeKind(event.target.value); setNodeParent(""); }}>
                  {Object.entries(kindLabels).map(([value, label]) => <option value={value} key={value}>{label}</option>)}
                </select></label>
                <label>Element nadrzędny<select required={nodeKind !== "machine"} value={nodeParent} onChange={(event) => setNodeParent(event.target.value)}>
                  <option value="">{nodeKind === "machine" ? "Element główny" : "Wybierz element"}</option>
                  {compatibleNodeParents(nodeKind).map((node) => <option value={node.id} key={node.id}>{kindLabels[node.kind]} · {node.name}</option>)}
                </select></label>
                <label>Nazwa<input value={nodeName} onChange={(event) => setNodeName(event.target.value)} required maxLength={200} /></label>
                <label>Oznaczenie<input value={nodeTag} onChange={(event) => setNodeTag(event.target.value)} maxLength={100} /></label>
                <label>Ilość<input type="number" min="0.0001" step="0.0001" value={nodeQuantity} onChange={(event) => setNodeQuantity(event.target.value)} required /></label>
                <label>Jednostka<input value={nodeUnit} onChange={(event) => setNodeUnit(event.target.value)} maxLength={32} placeholder="szt." /></label>
              </div>
              <button className="button button-primary" type="submit" disabled={saving}>{saving ? "Zapisywanie…" : "Dodaj do struktury"}</button>
            </form>}
          </section>

          <aside className="project-side-column">
            <section className="panel" aria-labelledby="project-data-title">
              <div className="panel-heading"><div><p className="eyebrow">Ustawienia</p><h2 id="project-data-title">Dane projektu</h2></div></div>
              <form className="project-data-form" onSubmit={updateProject}>
                <label>Nazwa<input name="name" defaultValue={project.name} required maxLength={200} readOnly={!canManageProject} /></label>
                <label>Opis<textarea name="description" defaultValue={project.description} rows={3} readOnly={!canManageProject} /></label>
                <label>Klient<input name="customer_name" defaultValue={project.customer_name} maxLength={200} readOnly={!canManageProject} /></label>
                <label>Status<select name="status" defaultValue={project.status} disabled={!canManageProject}>{Object.entries(statusLabels).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>
                <div className="date-fields"><label>Budżet<input type="number" name="budget" min="0" step="0.01" defaultValue={project.budget ?? ""} readOnly={!canManageProject} /></label><label>Waluta<input name="budget_currency" defaultValue={project.budget_currency} minLength={3} maxLength={3} readOnly={!canManageProject} /></label></div>
                <div className="date-fields"><label>Rozpoczęcie<input type="date" name="start_date" defaultValue={project.start_date ?? ""} readOnly={!canManageProject} /></label><label>Termin<input type="date" name="due_date" defaultValue={project.due_date ?? ""} readOnly={!canManageProject} /></label></div>
                {canManageProject && <button className="button button-primary" type="submit">Zapisz dane</button>}
              </form>
            </section>

            <section className="panel" aria-labelledby="project-members-title">
              <div className="panel-heading"><div><p className="eyebrow">Zespół</p><h2 id="project-members-title">Członkowie projektu</h2></div><span className="count-chip">{members.filter((member) => member.is_active).length}</span></div>
              {members.length ? <div className="project-member-list">{members.map((member) => <div className="project-member-row" key={member.id}><span className="avatar">{(member.first_name || member.email).slice(0, 1).toUpperCase()}</span><span><strong>{member.first_name || member.email}</strong><small>{member.email} · {member.role === "manager" ? "Kierownik" : member.role === "engineer" ? "Inżynier" : "Podgląd"}{member.is_active ? "" : " · Nieaktywny"}</small></span>{canManageMembers && member.is_active && <button type="button" className="text-button text-button-danger" onClick={() => void removeProjectMember(member)}>Usuń</button>}</div>)}</div> : <p className="settings-hint">Brak przypisanych członków.</p>}
              {canManageMembers && <form className="project-data-form member-assignment-form" onSubmit={addProjectMember}>
                <label>Osoba<select value={memberUserId} onChange={(event) => { setMemberUserId(event.target.value); setMemberRole("engineer"); }} required><option value="">Wybierz z organizacji</option>{availableMembers.map((member) => <option value={member.user_id} key={member.user_id}>{member.first_name || member.email} · {member.email}</option>)}</select></label>
                <label>Rola w projekcie<select value={memberRole} onChange={(event) => setMemberRole(event.target.value)}><option value="engineer">Inżynier</option><option value="viewer">Podgląd</option>{organizationMembers.some((member) => member.user_id === Number(memberUserId) && member.role === "project_manager") && <option value="manager">Kierownik</option>}</select></label>
                <button className="button button-quiet" type="submit" disabled={!availableMembers.length}>Przypisz osobę</button>
              </form>}
            </section>

            <section className="panel" aria-labelledby="templates-title">
              <div className="panel-heading"><div><p className="eyebrow">Ponowne użycie</p><h2 id="templates-title">Wzorce struktury</h2></div></div>
              {canEdit && <form className="project-data-form" onSubmit={createTemplate}>
                <label>Element do zapisania<select value={templateNode} onChange={(event) => setTemplateNode(event.target.value)} required>
                  <option value="">Wybierz element</option>{nodes.map((node) => <option value={node.id} key={node.id}>{kindLabels[node.kind]} · {node.name}</option>)}
                </select></label>
                <label>Nazwa wzorca<input value={templateName} onChange={(event) => setTemplateName(event.target.value)} required maxLength={160} /></label>
                <button className="button button-quiet" type="submit" disabled={!nodes.length}>Zapisz wzorzec organizacji</button>
              </form>}
              {canEdit && templates.length > 0 && <form className="project-data-form template-apply-form" onSubmit={applyTemplate}>
                <label>Wzorzec<select value={applyTemplateId} onChange={(event) => { setApplyTemplateId(event.target.value); setApplyParentId(""); }}>{templates.map((template) => <option value={template.id} key={template.id}>{template.name} · {template.node_count}</option>)}</select></label>
                <label>Element nadrzędny<select required={selectedTemplate?.root_kind !== "machine"} value={applyParentId} onChange={(event) => setApplyParentId(event.target.value)}><option value="">{selectedTemplate?.root_kind === "machine" ? "Nowa maszyna główna" : "Wybierz element"}</option>{compatibleTemplateParents.map((node) => <option value={node.id} key={node.id}>{kindLabels[node.kind]} · {node.name}</option>)}</select></label>
                <button className="button button-primary" type="submit">Zastosuj wzorzec</button>
              </form>}
              {templates.length === 0 && <p className="settings-hint">Zapisz fragment struktury, aby użyć go w projektach tej organizacji.</p>}
            </section>
          </aside>
        </div>
        <div className="security-note"><span className="security-icon" aria-hidden="true">✓</span><p>Dane projektu i jego struktura są ograniczone do aktywnej organizacji.</p></div>
      </div>
      <footer>MachineCore · bezpieczna przestrzeń pracy inżynierskiej</footer>
    </main>
  );
}
