"use client";

import { useEffect, useRef, useState } from "react";

type DemoFolder = {
  id: string;
  name: string;
  color: string;
  tasks: { title: string; done: boolean }[];
  children?: DemoFolder[];
};

const folders: DemoFolder[] = [
  {
    id: "mechanika", name: "Mechanika", color: "#5b8def",
    tasks: [{ title: "Sprawdź dokumentację napędu", done: true }, { title: "Zaplanuj montaż", done: false }],
    children: [{
      id: "naped", name: "Napęd główny", color: "#a779e9",
      tasks: [{ title: "Zweryfikuj dobór silnika", done: true }, { title: "Sprawdź mocowanie", done: false }, { title: "Test obciążenia", done: false }],
    }],
  },
  {
    id: "automatyka", name: "Automatyka", color: "#42b883",
    tasks: [{ title: "Przygotuj schemat sterowania", done: true }, { title: "Sprawdź czujniki", done: false }],
  },
  {
    id: "dokumentacja", name: "Dokumentacja", color: "#e5a93d",
    tasks: [{ title: "Uzupełnij instrukcję", done: false }],
  },
];

type DemoView = { selected: string; expanded: string[] };
const frames: DemoView[] = [
  { selected: "project", expanded: [] },
  { selected: "project", expanded: ["project"] },
  { selected: "mechanika", expanded: ["project"] },
  { selected: "mechanika", expanded: ["project", "mechanika"] },
  { selected: "naped", expanded: ["project", "mechanika"] },
  { selected: "automatyka", expanded: ["project", "mechanika"] },
];

function findFolder(id: string, items: DemoFolder[] = folders): DemoFolder | undefined {
  for (const item of items) {
    if (item.id === id) return item;
    const child = item.children && findFolder(id, item.children);
    if (child) return child;
  }
}

function folderPath(id: string, items: DemoFolder[] = folders): string[] {
  for (const item of items) {
    if (item.id === id) return [item.name];
    const child = folderPath(id, item.children ?? []);
    if (child.length) return [item.name, ...child];
  }
  return [];
}

function DemoPointer() {
  return <svg aria-hidden="true" className="demo-pointer" viewBox="0 0 20 24">
    <path d="M2 2 17 14l-7 1-3 7Z" fill="#ecf7ff" stroke="#14202c" strokeWidth="1.5" strokeLinejoin="round" />
  </svg>;
}

function collectTasks(items: DemoFolder[]): { title: string; done: boolean }[] {
  return items.flatMap((item) => [...item.tasks, ...collectTasks(item.children ?? [])]);
}

const allTasks = collectTasks(folders);

export function ProjectTreeDemo() {
  const sectionRef = useRef<HTMLElement>(null);
  const frameRef = useRef(0);
  const manualRef = useRef(false);
  const [view, setView] = useState<DemoView>(frames[0]);
  const [playing, setPlaying] = useState(false);
  const [checked, setChecked] = useState<Record<string, boolean>>({});

  useEffect(() => {
    const section = sectionRef.current;
    if (!section || !("IntersectionObserver" in window)) return;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) setPlaying(false);
      else if (!manualRef.current && !motion.matches) setPlaying(true);
    }, { threshold: 0.25 });
    const onMotionChange = () => {
      if (motion.matches) setPlaying(false);
    };
    observer.observe(section);
    motion.addEventListener("change", onMotionChange);
    return () => {
      observer.disconnect();
      motion.removeEventListener("change", onMotionChange);
    };
  }, []);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => {
      frameRef.current = (frameRef.current + 1) % frames.length;
      setView(frames[frameRef.current]);
    }, 1900);
    return () => window.clearInterval(timer);
  }, [playing]);

  function stopPlayback() {
    manualRef.current = true;
    setPlaying(false);
  }

  function select(id: string) {
    stopPlayback();
    setView((current) => ({ ...current, selected: id }));
  }

  function toggle(id: string) {
    stopPlayback();
    setView((current) => ({
      ...current,
      expanded: current.expanded.includes(id)
        ? current.expanded.filter((item) => item !== id)
        : [...current.expanded, id],
    }));
  }

  function togglePlayback() {
    manualRef.current = true;
    if (playing) {
      setPlaying(false);
    } else {
      frameRef.current = 0;
      setView(frames[0]);
      setPlaying(true);
    }
  }

  const selectedFolder = findFolder(view.selected);
  const tasks = selectedFolder ? selectedFolder.tasks : allTasks;
  const completed = tasks.filter((task) => checked[task.title] ?? task.done).length;
  const progress = tasks.length ? Math.round(completed / tasks.length * 100) : 0;
  const projectExpanded = view.expanded.includes("project");
  const clickTarget = playing
    ? ["project", "project-toggle", "mechanika", "mechanika-toggle", "naped", "automatyka"][frames.indexOf(view)]
    : null;

  function renderFolders(items: DemoFolder[]) {
    return items.map((folder) => {
      const expanded = view.expanded.includes(folder.id);
      return <div className="sidebar-folder-branch" key={folder.id}>
        <div className="demo-tree-row">
          {folder.children?.length ? <button
            aria-expanded={expanded}
            aria-label={`${expanded ? "Zwiń" : "Rozwiń"} podfoldery ${folder.name}`}
            className={`sidebar-expand-button sidebar-folder-expand-button${clickTarget === `${folder.id}-toggle` ? " demo-click-target" : ""}`}
            onClick={() => toggle(folder.id)}
            type="button"
          ><span className={`sidebar-chevron${expanded ? " is-open" : ""}`} />{clickTarget === `${folder.id}-toggle` && <DemoPointer />}</button> : <span className="sidebar-expand-spacer" />}
          <button
            aria-pressed={view.selected === folder.id}
            className={`demo-tree-select${view.selected === folder.id ? " is-active" : ""}${clickTarget === folder.id ? " demo-click-target" : ""}`}
            onClick={() => select(folder.id)}
            type="button"
          ><span aria-hidden="true" className="sidebar-folder-glyph" style={{ color: folder.color }} />{folder.name}{clickTarget === folder.id && <DemoPointer />}</button>
        </div>
        {expanded && folder.children && <div className="sidebar-folder-children demo-tree-reveal">{renderFolders(folder.children)}</div>}
      </div>;
    });
  }

  return (
    <section className="landing-tree-demo" id="przeplyw" ref={sectionRef} aria-labelledby="tree-demo-title">
      <div className="demo-heading">
        <div>
          <p className="landing-eyebrow"><span /> INTERAKTYWNY PRZYKŁAD</p>
          <h2 id="tree-demo-title">Poznaj drzewko projektu.</h2>
          <p>Rozwiń projekt, wybierz folder i zobacz zadania. Wypróbuj drzewko samodzielnie.</p>
        </div>
        <button className="demo-play-button" onClick={togglePlayback} type="button">
          <span aria-hidden="true">{playing ? "Ⅱ" : "▷"}</span> {playing ? "Wstrzymaj pokaz" : "Odtwórz pokaz"}
        </button>
      </div>
      <div className="demo-window" onFocus={stopPlayback}>
        <div className="demo-sidebar">
          <div className="demo-sidebar-brand"><span className="demo-brand-mark" aria-hidden="true">⌘</span><span><strong>MachineCore</strong><small>ENGINEERING WORKSPACE</small></span></div>
          <p className="demo-tree-label">PROJEKTY</p>
          <div className="demo-tree-row">
            <button
              aria-expanded={projectExpanded}
              aria-label={`${projectExpanded ? "Zwiń" : "Rozwiń"} projekt Modernizacja linii`}
              className={`sidebar-expand-button${clickTarget === "project-toggle" ? " demo-click-target" : ""}`}
              onClick={() => toggle("project")}
              type="button"
            ><span className={`sidebar-chevron${projectExpanded ? " is-open" : ""}`} />{clickTarget === "project-toggle" && <DemoPointer />}</button>
            <button
              aria-pressed={view.selected === "project"}
              className={`demo-tree-select${view.selected === "project" ? " is-active" : ""}${clickTarget === "project" ? " demo-click-target" : ""}`}
              onClick={() => select("project")}
              type="button"
            ><span aria-hidden="true" className="sidebar-project-glyph">⌘</span>Modernizacja linii{clickTarget === "project" && <DemoPointer />}</button>
          </div>
          {projectExpanded && <div className="demo-tree-children demo-tree-reveal">{renderFolders(folders)}</div>}
          <span className="demo-example-label">Dane przykładowe</span>
        </div>
        <div className="demo-preview" key={view.selected}>
          <div className="demo-breadcrumb">Modernizacja linii{folderPath(view.selected).map((name) => ` / ${name}`).join("")}</div>
          <h3>{selectedFolder?.name ?? "Modernizacja linii"}</h3>
          <div className="demo-progress-label"><span>Postęp zadań</span><strong>{progress}%</strong></div>
          <div className="demo-progress-track"><span style={{ width: `${progress}%` }} /></div>
          <p className="demo-task-heading">Zadania</p>
          <div className="demo-task-list">
            {tasks.map((task) => <label className="demo-task" key={task.title}>
              <input
                checked={checked[task.title] ?? task.done}
                onChange={(event) => {
                  stopPlayback();
                  setChecked((current) => ({ ...current, [task.title]: event.target.checked }));
                }}
                type="checkbox"
              />
              <span>{task.title}</span>
            </label>)}
          </div>
        </div>
      </div>
    </section>
  );
}
