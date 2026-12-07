import { create } from 'zustand';
import { CircuitData, JobInfo } from '../api/commands';

export interface SavedRunSnapshot {
  id: string;
  label: string;
  timestamp: string;
  backend: string;
  simulator: string;
  shots: number;
  seed?: number;
  versions: {
    sdk: string;
    gui: string;
  };
  circuit: CircuitData;
  noise?: Record<string, any>;
  counts: Record<string, number>;
  probabilities?: Record<string, number>;
}

const STORAGE_KEY = 'abirqu_saved_runs_v1';

function loadPersistedRuns(): SavedRunSnapshot[] {
  try {
    const raw = typeof window !== 'undefined' ? window.localStorage?.getItem(STORAGE_KEY) : null;
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function persistRuns(runs: SavedRunSnapshot[]) {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(runs.slice(0, 100)));
    }
  } catch {
    // Ignore storage quota errors
  }
}

export function formatRunAsCSV(run: SavedRunSnapshot): string {
  const total = Object.values(run.counts).reduce((a, b) => a + b, 0) || 1;
  const header = 'state,count,sampled_prob,exact_prob,backend,simulator,shots,seed,sdk_version';
  const rows = Object.entries(run.counts)
    .sort((a, b) => b[1] - a[1])
    .map(([state, count]) => {
      const pSample = (count / total).toFixed(6);
      const pExact = run.probabilities?.[state] !== undefined ? run.probabilities[state].toFixed(6) : '';
      return `${state},${count},${pSample},${pExact},${run.backend},${run.simulator},${run.shots},${run.seed ?? ''},${run.versions.sdk}`;
    });
  return [header, ...rows].join('\n');
}

export function formatRunAsJSON(run: SavedRunSnapshot): string {
  return JSON.stringify(run, null, 2);
}

export function formatRunAsNotebook(run: SavedRunSnapshot): string {
  const gateLines = (run.circuit.gates || []).map((g) => {
    const method = g.name.toLowerCase();
    const args = [...g.qubits, ...(g.params || [])].join(', ');
    return `c.${method}(${args})`;
  });

  const codeLines = [
    `import abirqu\n`,
    `\n`,
    `# Run ID: ${run.id} (${run.timestamp})\n`,
    `# Backend: ${run.backend} | Simulator: ${run.simulator} | Shots: ${run.shots} | Seed: ${run.seed ?? 'None'}\n`,
    `c = abirqu.Circuit(${run.circuit.num_qubits})\n`,
    ...gateLines.map((l) => `${l}\n`),
    `sim = abirqu.NumPySimulator(${run.circuit.num_qubits})\n`,
    `probs = sim.run_circuit(c)\n`,
    `print("Exact probabilities:", probs)\n`,
  ];

  const nb = {
    nbformat: 4,
    nbformat_minor: 5,
    metadata: {
      kernelspec: {
        display_name: 'Python 3',
        language: 'python',
        name: 'python3',
      },
      language_info: {
        name: 'python',
        version: '3.12.0',
      },
      abirqu: {
        versions: run.versions,
        run_id: run.id,
        seed: run.seed ?? null,
      },
    },
    cells: [
      {
        cell_type: 'markdown',
        metadata: {},
        source: [
          `# AbirQu Experiment: ${run.label}\n`,
          `- **Timestamp**: ${run.timestamp}\n`,
          `- **Backend**: \`${run.backend}\` (\`${run.simulator}\`)\n`,
          `- **Shots**: ${run.shots}, **Seed**: ${run.seed ?? 'random'}\n`,
          `- **SDK Version**: ${run.versions.sdk}\n`,
        ],
      },
      {
        cell_type: 'code',
        execution_count: null,
        metadata: {},
        outputs: [],
        source: codeLines,
      },
      {
        cell_type: 'markdown',
        metadata: {},
        source: [
          `## Recorded Measurement Counts\n`,
          '```json\n',
          JSON.stringify(run.counts, null, 2) + '\n',
          '```\n',
        ],
      },
    ],
  };

  return JSON.stringify(nb, null, 2);
}

interface JobState {
  jobs: JobInfo[];
  activeJobId: string | null;
  results: Record<string, any>;
  savedRuns: SavedRunSnapshot[];
  compareRunIds: [string | null, string | null];

  addJob: (job: JobInfo) => void;
  updateJob: (job: JobInfo) => void;
  setActiveJob: (jobId: string | null) => void;
  setResults: (jobId: string, results: any) => void;
  saveRunSnapshot: (snapshot: Omit<SavedRunSnapshot, 'id' | 'timestamp'> & { id?: string; timestamp?: string }) => SavedRunSnapshot;
  deleteSavedRun: (id: string) => void;
  clearSavedRuns: () => void;
  setCompareRunIds: (ids: [string | null, string | null]) => void;
  clearJobs: () => void;
}

export const useJobStore = create<JobState>((set) => ({
  jobs: [],
  activeJobId: null,
  results: {},
  savedRuns: loadPersistedRuns(),
  compareRunIds: [null, null],

  addJob: (job) =>
    set((state) => ({
      jobs: [job, ...state.jobs],
      activeJobId: job.job_id,
    })),

  updateJob: (job) =>
    set((state) => ({
      jobs: state.jobs.map((j) => (j.job_id === job.job_id ? job : j)),
    })),

  setActiveJob: (jobId) => set({ activeJobId: jobId }),

  setResults: (jobId, results) =>
    set((state) => ({
      results: { ...state.results, [jobId]: results },
    })),

  saveRunSnapshot: (snapshot) => {
    const full: SavedRunSnapshot = {
      ...snapshot,
      id: snapshot.id || `run-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      timestamp: snapshot.timestamp || new Date().toISOString(),
    };
    set((state) => {
      const next = [full, ...state.savedRuns.filter((r) => r.id !== full.id)].slice(0, 100);
      persistRuns(next);
      return { savedRuns: next };
    });
    return full;
  },

  deleteSavedRun: (id) =>
    set((state) => {
      const next = state.savedRuns.filter((r) => r.id !== id);
      persistRuns(next);
      return {
        savedRuns: next,
        compareRunIds: [
          state.compareRunIds[0] === id ? null : state.compareRunIds[0],
          state.compareRunIds[1] === id ? null : state.compareRunIds[1],
        ],
      };
    }),

  clearSavedRuns: () => {
    persistRuns([]);
    set({ savedRuns: [], compareRunIds: [null, null] });
  },

  setCompareRunIds: (ids) => set({ compareRunIds: ids }),

  clearJobs: () => set({ jobs: [], activeJobId: null, results: {} }),
}));
