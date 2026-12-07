import Editor from "@monaco-editor/react";
import type { ThemeMode } from "../hooks/useTheme";

interface CodeEditorFieldProps {
  id: string;
  label: string;
  value: string;
  onChange?: (next: string) => void;
  language?: string;
  height?: string;
  readOnly?: boolean;
  theme?: ThemeMode;
}

export function CodeEditorField({
  id,
  label,
  value,
  onChange,
  language = "python",
  height = "300px",
  readOnly = false,
  theme = "dark",
}: CodeEditorFieldProps) {
  // In jsdom/unit tests, render a clean accessible textarea so interactions work deterministically.
  const isTestEnv = import.meta.env.MODE === "test";

  return (
    <div className="field field-grow">
      <label htmlFor={id}>{label}</label>
      <div className="editor-shell">
        {isTestEnv ? (
          <textarea
            id={id}
            aria-label={label}
            className="textarea code-font"
            style={{ minHeight: height, border: "none", borderRadius: 0 }}
            value={value}
            readOnly={readOnly}
            onChange={(e) => onChange?.(e.target.value)}
          />
        ) : (
          <Editor
            height={height}
            language={language}
            value={value}
            theme={theme === "dark" ? "vs-dark" : "light"}
            onChange={(val) => onChange?.(val ?? "")}
            loading={
              <textarea
                id={id}
                aria-label={label}
                className="textarea code-font"
                style={{ minHeight: height, border: "none", borderRadius: 0 }}
                value={value}
                readOnly={readOnly}
                onChange={(e) => onChange?.(e.target.value)}
              />
            }
            options={{
              readOnly,
              minimap: { enabled: false },
              fontSize: 13,
              scrollBeyondLastLine: false,
              automaticLayout: true,
              tabSize: 4,
            }}
          />
        )}
      </div>
    </div>
  );
}
