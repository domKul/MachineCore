"use client";

import type { CSSProperties } from "react";

export const FOLDER_COLORS = [
  { value: "#5B8DEF", label: "Niebieski" },
  { value: "#42B883", label: "Zielony" },
  { value: "#A779E9", label: "Fioletowy" },
  { value: "#E5A93D", label: "Bursztynowy" },
  { value: "#EF6B73", label: "Koralowy" },
  { value: "#3CBCC3", label: "Turkusowy" },
];

export function FolderColorPicker({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <fieldset className="folder-color-picker">
      <legend>Kolor folderu</legend>
      <div aria-label="Kolor folderu" className="folder-color-options" role="radiogroup">
        {FOLDER_COLORS.map((color) => (
          <button
            aria-checked={value === color.value}
            aria-label={color.label}
            className={value === color.value ? "is-selected" : ""}
            key={color.value}
            onClick={() => onChange(color.value)}
            role="radio"
            style={{ "--folder-swatch": color.value } as CSSProperties}
            title={color.label}
            type="button"
          ><span /></button>
        ))}
      </div>
      <span className="folder-color-picker-label">{FOLDER_COLORS.find((color) => color.value === value)?.label}</span>
    </fieldset>
  );
}
