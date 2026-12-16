"use client";

import "@xyflow/react/dist/style.css";

import {
  Background, Handle, Position, ReactFlow, ViewportPortal,
  type Edge, type Node, type NodeProps, type ReactFlowInstance,
} from "@xyflow/react";
import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";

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
};
type DemoNode = Node<DemoNodeData, "demo">;
const sequence = ["project", "mechanika", "naped", "automatyka", "dokumentacja"];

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

function DemoMapNode({ data }: NodeProps<DemoNode>) {
  const completed = data.tasks.filter((task) => task.done).length;
  const percent = data.tasks.length ? Math.round(completed / data.tasks.length * 100) : 0;
  const status = percent === 100 ? "Ukończony" : percent ? "W trakcie" : "Nierozpoczęty";
  return (
    <article
      className={`${data.kind === "project" ? "map-project-node" : "map-folder-node"}${data.active ? " demo-map-active" : ""}`}
      style={{ "--folder-accent": data.color } as CSSProperties}
    >
      <span className="map-node-kicker">{data.kind === "project" ? "Projekt" : "Folder"}</span>
      <strong className="demo-map-node-title">{data.title}</strong>
      <span className="map-node-progress">{percent}%{data.kind === "folder" ? ` · ${status}` : ""}</span>
      <span className="map-node-tasks">{completed}/{data.tasks.length} zadań</span>
      <span className="map-node-progress-track"><span style={{ width: `${percent}%` }} /></span>
      {data.kind === "folder" && data.active && <div className="map-node-task-list">
        {data.tasks.map((task) => <div className={task.done ? "is-complete" : ""} key={task.title}>
          <span className="demo-task-check">{task.done ? "✓" : "·"}</span>
          <span>{task.title}</span>
        </div>)}
      </div>}
      <MapHandles folder={data.kind === "folder"} />
    </article>
  );
}

function DemoCursor({ position }: { position: { x: number; y: number } }) {
  return <div className="demo-map-cursor" style={{ left: position.x + 65, top: position.y + 24 }}>
    <span key={`${position.x}:${position.y}`} className="demo-map-cursor-ripple" />
    <svg viewBox="0 0 20 24"><path d="M2 2 17 14l-7 1-3 7Z" fill="#ecf7ff" stroke="#14202c" strokeWidth="1.5" strokeLinejoin="round" /></svg>
  </div>;
}

const nodeTypes = { demo: DemoMapNode };

export function ProjectMapDemo() {
  const sectionRef = useRef<HTMLElement>(null);
  const canvasRef = useRef<HTMLDivElement>(null);
  const flowRef = useRef<ReactFlowInstance<DemoNode, Edge> | null>(null);
  const pausedRef = useRef(false);
  const stepRef = useRef(0);
  const [compact, setCompact] = useState(false);
  const [selected, setSelected] = useState("project");
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    const section = sectionRef.current;
    if (!section || !("IntersectionObserver" in window)) return;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const observer = new IntersectionObserver(([entry]) => {
      setPlaying(entry.isIntersecting && !pausedRef.current && !motion.matches);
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
    const observer = new ResizeObserver(([entry]) => setCompact(entry.contentRect.width < 600));
    observer.observe(canvas);
    return () => observer.disconnect();
  }, []);

  const positions = useMemo<Record<string, { x: number; y: number }>>((): Record<string, { x: number; y: number }> => {
    if (compact) return {
      project: { x: 0, y: -290 },
      mechanika: { x: -165, y: 0 },
      automatyka: { x: 165, y: 0 },
      naped: { x: -165, y: 310 },
      dokumentacja: { x: 165, y: 310 },
    };
    return Object.fromEntries([
      [project.id, project.position],
      ...folders.map((folder) => [folder.id, folder.position] as const),
    ]);
  }, [compact]);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      void flowRef.current?.fitView({ padding: 0.13, maxZoom: 1 });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [compact]);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => {
      stepRef.current = (stepRef.current + 1) % sequence.length;
      setSelected(sequence[stepRef.current]);
    }, 2400);
    return () => window.clearInterval(timer);
  }, [playing]);

  useEffect(() => {
    const flow = flowRef.current;
    if (!playing || !flow) return;
    const point = positions[selected];
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const zoom = flow.getViewport().zoom;
    void flow.setCenter(point.x * 0.12, point.y * 0.12, { zoom, duration: reduced ? 0 : 900 });
  }, [playing, positions, selected]);

  const nodes = useMemo<DemoNode[]>(() => [
    {
      id: project.id, type: "demo", position: positions.project,
      data: {
        title: project.title, kind: "project", color: "#78a5ff",
        active: selected === project.id, tasks: folders.flatMap((folder) => folder.tasks),
      },
    },
    ...folders.map((folder): DemoNode => ({
      id: folder.id, type: "demo", position: positions[folder.id],
      data: {
        title: folder.title, kind: "folder", color: folder.color,
        active: selected === folder.id, tasks: folder.tasks,
      },
    })),
  ], [positions, selected]);

  const edges = useMemo<Edge[]>(() => folders.map((folder) => {
    const parentId = folder.parent ?? project.id;
    const { sourceSide, targetSide } = getConnectionSides(positions[parentId], positions[folder.id]);
    return {
      id: `${parentId}-${folder.id}`,
      source: parentId, target: folder.id,
      sourceHandle: `source-${sourceSide}`, targetHandle: `target-${targetSide}`,
      type: "smoothstep", animated: playing && selected === folder.id,
      style: { stroke: folder.color, strokeWidth: selected === folder.id ? 3 : 2 },
      selectable: false,
    };
  }), [playing, positions, selected]);

  function togglePlayback() {
    pausedRef.current = playing;
    if (!playing) {
      stepRef.current = 0;
      setSelected(sequence[0]);
    }
    setPlaying(!playing);
  }

  return (
    <section className="landing-map-demo" id="przeplyw" ref={sectionRef} aria-labelledby="map-demo-title">
      <div className="demo-heading">
        <div>
          <p className="landing-eyebrow"><span /> PRZYKŁADOWY PROJEKT</p>
          <h2 id="map-demo-title">Mapa projektu w działaniu.</h2>
          <p>Węzły, zadania i zależności w jednym widoku.</p>
        </div>
        <button className="demo-play-button" onClick={togglePlayback} type="button" aria-label={playing ? "Wstrzymaj animację mapy" : "Odtwórz animację mapy"}>
          <span aria-hidden="true">{playing ? "Ⅱ" : "▷"}</span> {playing ? "Pauza" : "Odtwórz"}
        </button>
      </div>
      <div className="project-map-canvas landing-map-canvas" ref={canvasRef} aria-hidden="true" inert>
        <ReactFlow<DemoNode>
          nodes={nodes}
          edges={edges}
          onInit={(flow) => { flowRef.current = flow; }}
          nodeTypes={nodeTypes}
          nodeOrigin={[0.5, 0.5]}
          fitView
          fitViewOptions={{ padding: 0.13, maxZoom: 1 }}
          nodesDraggable={false}
          nodesConnectable={false}
          nodesFocusable={false}
          edgesFocusable={false}
          elementsSelectable={false}
          panOnDrag={false}
          panOnScroll={false}
          zoomOnScroll={false}
          zoomOnPinch={false}
          zoomOnDoubleClick={false}
          preventScrolling={false}
          deleteKeyCode={null}
          minZoom={0.15}
          maxZoom={1}
        >
          <Background color="#344356" gap={24} size={1} />
          {playing && <ViewportPortal><DemoCursor position={positions[selected]} /></ViewportPortal>}
        </ReactFlow>
        <span className="demo-map-label">Dane przykładowe</span>
      </div>
      <p className="demo-map-description">Przykładowa mapa pokazuje projekt Modernizacja linii, foldery Mechanika, Automatyka i Dokumentacja oraz podfolder Napęd główny.</p>
    </section>
  );
}
