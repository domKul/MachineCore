"use client";

import "@xyflow/react/dist/style.css";

import {
  Background, Controls, Handle, Position, ReactFlow,
  type Edge, type Node, type NodeProps, type ReactFlowInstance,
} from "@xyflow/react";
import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties } from "react";

import { getConnectionSides } from "@/lib/project-map-layout";

type DemoItem = {
  id: string;
  title: string;
  color: string;
  parent: string | null;
  position: { x: number; y: number };
  tasks: { title: string; done: boolean }[];
};

const project = { id: "project", title: "Modernizacja linii", position: { x: 0, y: 0 } };
const folders: DemoItem[] = [
  {
    id: "mechanika", title: "Mechanika", color: "#5b8def", parent: null,
    position: { x: -420, y: -230 },
    tasks: [{ title: "Sprawdź dokumentację napędu", done: true }, { title: "Zaplanuj montaż", done: false }],
  },
  {
    id: "automatyka", title: "Automatyka", color: "#42b883", parent: null,
    position: { x: 420, y: -230 },
    tasks: [{ title: "Przygotuj schemat sterowania", done: true }, { title: "Sprawdź czujniki", done: false }],
  },
  {
    id: "naped", title: "Napęd główny", color: "#a779e9", parent: "mechanika",
    position: { x: -420, y: 230 },
    tasks: [{ title: "Zweryfikuj dobór silnika", done: true }, { title: "Sprawdź mocowanie", done: false }],
  },
  {
    id: "dokumentacja", title: "Dokumentacja", color: "#e5a93d", parent: null,
    position: { x: 420, y: 230 },
    tasks: [{ title: "Uzupełnij instrukcję", done: false }],
  },
];

type DemoNodeData = {
  title: string;
  color: string;
  kind: "project" | "folder";
  active: boolean;
  tasks: { title: string; done: boolean }[];
  select: (id: string) => void;
  toggleTask: (title: string) => void;
};
type DemoNode = Node<DemoNodeData, "demo">;

function MapHandles({ folder }: { folder: boolean }) {
  const sides = [
    ["top", Position.Top], ["right", Position.Right],
    ["bottom", Position.Bottom], ["left", Position.Left],
  ] as const;
  return <>{sides.map(([side, position]) => <span key={side}>
    <Handle id={`source-${side}`} type="source" position={position} />
    {folder && <Handle id={`target-${side}`} type="target" position={position} />}
  </span>)}</>;
}

function DemoMapNode({ id, data }: NodeProps<DemoNode>) {
  const completed = data.tasks.filter((task) => task.done).length;
  const percent = data.tasks.length ? Math.round(completed / data.tasks.length * 100) : 0;
  const status = percent === 100 ? "Ukończony" : percent ? "W trakcie" : "Nierozpoczęty";
  return (
    <article
      className={`${data.kind === "project" ? "map-project-node" : "map-folder-node"}${data.active ? " demo-map-active" : ""}`}
      style={{ "--folder-accent": data.color } as CSSProperties}
    >
      <span className="map-node-kicker">{data.kind === "project" ? "Projekt" : "Folder"}</span>
      <button
        aria-pressed={data.active}
        className="demo-map-node-title nodrag nopan"
        onClick={(event) => { event.stopPropagation(); data.select(id); }}
        type="button"
      >{data.title}</button>
      <span className="map-node-progress">{percent}%{data.kind === "folder" ? ` · ${status}` : ""}</span>
      <span className="map-node-tasks">{completed}/{data.tasks.length} zadań</span>
      <span className="map-node-progress-track"><span style={{ width: `${percent}%` }} /></span>
      {data.kind === "folder" && data.active && <div
        className="map-node-task-list nodrag nopan"
        onClick={(event) => event.stopPropagation()}
        onPointerDown={(event) => event.stopPropagation()}
      >
        {data.tasks.map((task) => <label className={task.done ? "is-complete" : ""} key={task.title}>
          <input type="checkbox" checked={task.done} onChange={() => data.toggleTask(task.title)} />
          <span>{task.title}</span>
        </label>)}
      </div>}
      <MapHandles folder={data.kind === "folder"} />
    </article>
  );
}

const nodeTypes = { demo: DemoMapNode };
const sequence = ["project", "mechanika", "naped", "automatyka", "dokumentacja"];

export function ProjectMapDemo() {
  const sectionRef = useRef<HTMLElement>(null);
  const canvasRef = useRef<HTMLDivElement>(null);
  const flowRef = useRef<ReactFlowInstance<DemoNode, Edge> | null>(null);
  const [compact, setCompact] = useState(false);
  const manualRef = useRef(false);
  const stepRef = useRef(0);
  const [selected, setSelected] = useState("project");
  const [playing, setPlaying] = useState(false);
  const [changes, setChanges] = useState<Record<string, boolean>>({});

  useEffect(() => {
    const section = sectionRef.current;
    if (!section || !("IntersectionObserver" in window)) return;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) setPlaying(false);
      else if (!manualRef.current && !motion.matches) setPlaying(true);
    }, { threshold: 0.2 });
    const onMotionChange = () => { if (motion.matches) setPlaying(false); };
    observer.observe(section);
    motion.addEventListener("change", onMotionChange);
    return () => {
      observer.disconnect();
      motion.removeEventListener("change", onMotionChange);
    };
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !("ResizeObserver" in window)) return;
    const observer = new ResizeObserver(([entry]) => setCompact(entry.contentRect.width < 700));
    observer.observe(canvas);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      window.requestAnimationFrame(() => {
        void flowRef.current?.fitView({ padding: 0.14, maxZoom: 1 });
      });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [compact]);

  const positions = useMemo<Record<string, { x: number; y: number }>>((): Record<string, { x: number; y: number }> => {
    if (compact) return {
      project: { x: 0, y: -300 },
      mechanika: { x: -190, y: 0 },
      automatyka: { x: 190, y: 0 },
      naped: { x: -190, y: 320 },
      dokumentacja: { x: 190, y: 320 },
    };
    return Object.fromEntries([
      [project.id, project.position],
      ...folders.map((folder) => [folder.id, folder.position] as const),
    ]);
  }, [compact]);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => {
      stepRef.current = (stepRef.current + 1) % sequence.length;
      setSelected(sequence[stepRef.current]);
    }, 2400);
    return () => window.clearInterval(timer);
  }, [playing]);

  const pause = useCallback(() => {
    manualRef.current = true;
    setPlaying(false);
  }, []);

  const select = useCallback((id: string) => {
    pause();
    setSelected((current) => current === id && id !== "project" ? "project" : id);
  }, [pause]);

  const toggleTask = useCallback((title: string) => {
    pause();
    const initial = folders.flatMap((folder) => folder.tasks).find((task) => task.title === title)?.done ?? false;
    setChanges((current) => ({ ...current, [title]: !(current[title] ?? initial) }));
  }, [pause]);

  const nodes = useMemo<DemoNode[]>(() => {
    const withChanges = (tasks: DemoNodeData["tasks"]) =>
      tasks.map((task) => ({ ...task, done: changes[task.title] ?? task.done }));
    return [
      {
        id: project.id, type: "demo", position: positions.project,
        data: {
          title: project.title, kind: "project", color: "#78a5ff",
          active: selected === project.id,
          tasks: withChanges(folders.flatMap((folder) => folder.tasks)),
          select, toggleTask,
        },
      },
      ...folders.map((folder): DemoNode => ({
        id: folder.id, type: "demo", position: positions[folder.id],
        data: {
          title: folder.title, kind: "folder", color: folder.color,
          active: selected === folder.id, tasks: withChanges(folder.tasks), select, toggleTask,
        },
      })),
    ];
  }, [changes, positions, select, selected, toggleTask]);

  const edges = useMemo<Edge[]>(() => folders.map((folder) => {
    const parent = folder.parent ? folders.find((item) => item.id === folder.parent)! : project;
    const { sourceSide, targetSide } = getConnectionSides(positions[parent.id], positions[folder.id]);
    return {
      id: `${parent.id}-${folder.id}`,
      source: parent.id, target: folder.id,
      sourceHandle: `source-${sourceSide}`, targetHandle: `target-${targetSide}`,
      type: "smoothstep", animated: selected === folder.id,
      style: { stroke: folder.color, strokeWidth: selected === folder.id ? 3 : 2 },
      selectable: false,
    };
  }), [positions, selected]);

  function togglePlayback() {
    manualRef.current = true;
    if (playing) setPlaying(false);
    else {
      stepRef.current = 0;
      setSelected(sequence[0]);
      setPlaying(true);
    }
  }

  return (
    <section className="landing-map-demo" id="przeplyw" ref={sectionRef} aria-labelledby="map-demo-title">
      <div className="demo-heading">
        <div>
          <p className="landing-eyebrow"><span /> INTERAKTYWNY PRZYKŁAD</p>
          <h2 id="map-demo-title">Poznaj mapę projektu.</h2>
          <p>Kliknij węzeł, aby zobaczyć jego zadania. Przesuwaj mapę i zmieniaj przybliżenie.</p>
        </div>
        <button className="demo-play-button" onClick={togglePlayback} type="button">
          <span aria-hidden="true">{playing ? "Ⅱ" : "▷"}</span> {playing ? "Wstrzymaj pokaz" : "Odtwórz pokaz"}
        </button>
      </div>
      <div className="project-map-canvas landing-map-canvas" ref={canvasRef} onPointerDown={pause} onFocus={pause}>
        <ReactFlow<DemoNode>
          nodes={nodes}
          edges={edges}
          onInit={(flow) => { flowRef.current = flow; }}
          nodeTypes={nodeTypes}
          nodeOrigin={[0.5, 0.5]}
          fitView
          fitViewOptions={{ padding: 0.12, maxZoom: 1 }}
          nodesDraggable={false}
          nodesConnectable={false}
          elementsSelectable={false}
          deleteKeyCode={null}
          zoomOnScroll={false}
          minZoom={0.25}
          maxZoom={1.5}
          onNodeClick={(_event, node) => select(node.id)}
          aria-label="Przykładowa mapa projektu"
        >
          <Background color="#344356" gap={24} size={1} />
          <Controls position="bottom-right" showInteractive={false} />
        </ReactFlow>
        <span className="demo-map-label">Dane przykładowe</span>
      </div>
    </section>
  );
}
