import React, { useState, useEffect, useCallback } from 'react';
import { api, TutorialSummary, TutorialDetail } from '../../api/commands';

const PROGRESS_STORAGE_KEY = 'abirqu_completed_tutorials_v1';

function loadProgress(): string[] {
  try {
    const raw = typeof window !== 'undefined' ? window.localStorage?.getItem(PROGRESS_STORAGE_KEY) : null;
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export default function TutorialsPanel() {
  const [tutorials, setTutorials] = useState<TutorialSummary[]>([]);
  const [search, setSearch] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<TutorialDetail | null>(null);
  const [cellCode, setCellCode] = useState<Record<number, string>>({});
  const [cellOutput, setCellOutput] = useState<Record<number, { stdout: string; stderr: string; ok: boolean }>>({});
  const [checkFeedback, setCheckFeedback] = useState<{ passed: boolean; feedback: string } | null>(null);
  const [completedIds, setCompletedIds] = useState<string[]>(loadProgress);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.listTutorials()
      .then((res) => {
        setTutorials(res.tutorials || []);
        setLoading(false);
        if (res.tutorials && res.tutorials.length > 0 && !selectedId) {
          openTutorial(res.tutorials[0].id);
        }
      })
      .catch(() => setLoading(false));
  }, []);

  const markCompleted = useCallback((id: string) => {
    setCompletedIds((prev) => {
      if (prev.includes(id)) return prev;
      const next = [...prev, id];
      try {
        window.localStorage?.setItem(PROGRESS_STORAGE_KEY, JSON.stringify(next));
      } catch {}
      return next;
    });
  }, []);

  const openTutorial = async (id: string) => {
    setSelectedId(id);
    setCheckFeedback(null);
    setCellOutput({});
    try {
      const d = await api.getTutorial(id);
      setDetail(d);
      const codes: Record<number, string> = {};
      (d.cells || []).forEach((c) => {
        codes[c.cell_index] = c.code;
      });
      setCellCode(codes);
    } catch {}
  };

  const handleRunCell = async (cellIdx: number) => {
    const code = cellCode[cellIdx] || '';
    try {
      const res = await api.runTutorialCell(code);
      setCellOutput((prev) => ({
        ...prev,
        [cellIdx]: { stdout: res.stdout || '', stderr: res.stderr || '', ok: res.success },
      }));
    } catch (e: any) {
      setCellOutput((prev) => ({
        ...prev,
        [cellIdx]: { stdout: '', stderr: String(e), ok: false },
      }));
    }
  };

  const handleCheckAnswer = async () => {
    if (!detail) return;
    const combinedCode = (detail.cells || []).map((c) => cellCode[c.cell_index] ?? c.code).join('\n\n');
    try {
      const res = await api.checkTutorialAnswer(detail.id, combinedCode);
      setCheckFeedback({ passed: res.passed, feedback: res.feedback });
      if (res.passed) {
        markCompleted(detail.id);
      }
    } catch (e: any) {
      setCheckFeedback({ passed: false, feedback: String(e) });
    }
  };

  const filtered = tutorials.filter(
    (t) => !search || t.title.toLowerCase().includes(search.toLowerCase()) || t.id.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="flex h-full bg-[var(--bg-primary)] overflow-hidden text-xs">
      {/* Left Tutorial List */}
      <div className="w-64 border-r border-[var(--border)] bg-[var(--bg-panel)] flex flex-col">
        <div className="p-2.5 border-b border-[var(--border)] space-y-2">
          <div className="flex items-center justify-between">
            <span className="font-bold text-[var(--text-primary)]">Tutorials ({tutorials.length})</span>
            <span className="text-[10px] font-mono text-emerald-400">
              {completedIds.length}/{tutorials.length} done
            </span>
          </div>
          <input
            type="text"
            aria-label="Search tutorials"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter tutorials..."
            className="w-full px-2 py-1 rounded bg-[var(--bg-input)] border border-[var(--border)] text-[11px]"
          />
        </div>

        <div className="flex-1 overflow-y-auto p-1.5 space-y-0.5">
          {loading && <div className="p-4 text-center text-[var(--text-muted)]">Loading tutorials...</div>}
          {filtered.map((t) => {
            const done = completedIds.includes(t.id);
            const active = selectedId === t.id;
            return (
              <button
                key={t.id}
                onClick={() => openTutorial(t.id)}
                className={`w-full text-left px-2 py-1.5 rounded flex items-center gap-1.5 text-[11px] transition-colors ${
                  active ? 'bg-violet-600/20 text-violet-300 border border-violet-500/30' : 'hover:bg-[var(--bg-hover)] text-[var(--text-secondary)]'
                }`}
              >
                <span className={done ? 'text-emerald-400' : 'text-[var(--text-muted)]'}>
                  {done ? '✓' : `${t.index}.`}
                </span>
                <span className="truncate flex-1">{t.title}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Right Tutorial Viewer & Runnable Cells */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {!detail ? (
          <div className="text-center text-[var(--text-muted)] py-12">Select a tutorial from the list</div>
        ) : (
          <>
            <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
              <div>
                <h2 className="text-base font-bold text-[var(--text-primary)]">{detail.title}</h2>
                <p className="text-[11px] text-[var(--text-muted)]">{detail.cells.length} interactive code cells</p>
              </div>
              <button
                onClick={handleCheckAnswer}
                className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs"
              >
                Check My Answer
              </button>
            </div>

            {checkFeedback && (
              <div
                className={`p-2.5 rounded-lg border text-xs ${
                  checkFeedback.passed
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                    : 'bg-red-500/10 border-red-500/30 text-red-300'
                }`}
              >
                {checkFeedback.feedback}
              </div>
            )}

            <div className="space-y-3">
              {detail.cells.map((cell) => {
                const out = cellOutput[cell.cell_index];
                return (
                  <div key={cell.cell_index} className="rounded-xl border border-[var(--border)] bg-[var(--bg-card)] overflow-hidden">
                    <div className="px-3 py-1.5 border-b border-[var(--border)] bg-[var(--bg-panel)] flex items-center justify-between">
                      <span className="font-mono text-[10px] text-[var(--text-muted)]">
                        Cell #{cell.cell_index + 1} (Python)
                      </span>
                      <button
                        onClick={() => handleRunCell(cell.cell_index)}
                        className="px-2 py-0.5 rounded bg-violet-600 hover:bg-violet-500 text-white text-[10px] font-semibold"
                      >
                        ▶ Run Cell
                      </button>
                    </div>
                    <textarea
                      aria-label={`Tutorial Cell ${cell.cell_index + 1}`}
                      value={cellCode[cell.cell_index] ?? cell.code}
                      onChange={(e) => setCellCode((prev) => ({ ...prev, [cell.cell_index]: e.target.value }))}
                      rows={Math.min(12, Math.max(3, (cellCode[cell.cell_index] ?? cell.code).split('\n').length))}
                      className="w-full p-2.5 bg-[var(--bg-input)] text-[var(--text-primary)] font-mono text-[11px] focus:outline-none"
                    />
                    {out && (
                      <div
                        className={`p-2 border-t border-[var(--border)] font-mono text-[10px] whitespace-pre-wrap ${
                          out.ok ? 'text-emerald-300 bg-emerald-950/20' : 'text-red-300 bg-red-950/20'
                        }`}
                      >
                        {out.stdout || out.stderr || '(no output)'}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
