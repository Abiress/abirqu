import React, { useEffect, useState, useCallback } from 'react';
import { useJobStore } from '../../stores/jobStore';
import { api } from '../../api/commands';

export default function JobDashboard() {
  const { jobs, activeJobId, setActiveJob, addJob, updateJob, setResults, clearJobs } = useJobStore();
  const [syncing, setSyncing] = useState(false);

  const syncFromBackend = useCallback(async () => {
    setSyncing(true);
    try {
      const serverJobs = await api.listJobs();
      if (Array.isArray(serverJobs)) {
        const existingIds = new Set(useJobStore.getState().jobs.map((j) => j.job_id));
        for (const sj of serverJobs) {
          if (existingIds.has(sj.job_id)) {
            updateJob(sj);
          } else {
            addJob(sj);
          }
        }
      }
    } catch {
      // ignore if backend not started yet
    } finally {
      setSyncing(false);
    }
  }, [addJob, updateJob]);

  useEffect(() => {
    syncFromBackend();
  }, [syncFromBackend]);

  const handleCancelJob = async (e: React.MouseEvent, jobId: string) => {
    e.stopPropagation();
    try {
      await api.cancelJob(jobId);
      const st = await api.getJobStatus(jobId);
      updateJob(st);
    } catch {}
  };

  const handleRetrieveResult = async (e: React.MouseEvent, jobId: string) => {
    e.stopPropagation();
    try {
      const res = await api.getResults(jobId);
      if (res && !res.error) {
        setResults(jobId, res);
        setActiveJob(jobId);
      }
    } catch {}
  };

  const statusConfig: Record<string, { icon: string; color: string; bg: string }> = {
    completed: { icon: '✓', color: 'text-[var(--accent-success)]', bg: 'bg-[var(--accent-success)]/10' },
    running: { icon: '⟳', color: 'text-[var(--accent-warning)]', bg: 'bg-[var(--accent-warning)]/10' },
    failed: { icon: '✗', color: 'text-[var(--accent-error)]', bg: 'bg-[var(--accent-error)]/10' },
    cancelled: { icon: '⊘', color: 'text-[var(--text-muted)]', bg: 'bg-[var(--text-muted)]/10' },
    pending: { icon: '○', color: 'text-[var(--text-muted)]', bg: 'bg-[var(--text-muted)]/10' },
  };

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between px-2 py-1.5 border-b border-[var(--border)] bg-[var(--bg-card)] text-[10px]">
        <span className="font-semibold text-[var(--text-secondary)]">Jobs ({jobs.length})</span>
        <button
          onClick={syncFromBackend}
          disabled={syncing}
          className="px-1.5 py-0.5 rounded bg-[var(--bg-input)] hover:bg-[var(--bg-hover)] text-[var(--text-muted)]"
        >
          {syncing ? 'Syncing...' : 'Refresh'}
        </button>
      </div>

      <div className="flex-1 overflow-auto p-1.5">
        {jobs.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-[var(--text-muted)]">
            <span className="text-2xl mb-2 opacity-30">📋</span>
            <span className="text-[11px]">No jobs yet</span>
            <span className="text-[10px] opacity-50 mt-0.5">Click Run to execute a circuit</span>
          </div>
        ) : (
          <div className="space-y-1">
            {jobs.map((job) => {
              const cfg = statusConfig[job.status] || statusConfig.pending;
              return (
                <div
                  key={job.job_id}
                  onClick={() => setActiveJob(job.job_id)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') setActiveJob(job.job_id);
                  }}
                  className={`w-full text-left p-2 rounded-lg text-xs transition-all duration-150 cursor-pointer ${
                    activeJobId === job.job_id
                      ? 'bg-[var(--accent-primary)]/10 border border-[var(--accent-primary)]/20'
                      : 'panel-hover border border-transparent'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <span className={`w-5 h-5 rounded-md flex items-center justify-center text-[10px] font-bold ${cfg.bg} ${cfg.color}`}>
                      {cfg.icon}
                    </span>
                    <div className="flex-1 min-w-0">
                      <div className="font-mono text-[var(--text-primary)] truncate flex items-center gap-1">
                        <span>{job.job_id.slice(0, 8)}</span>
                        {job.execution_mode === 'local_simulation' && (
                          <span className="px-1 py-0.2 rounded bg-amber-500/20 text-amber-300 text-[8px] font-bold">
                            LOCAL SIM
                          </span>
                        )}
                      </div>
                      <div className="text-[10px] text-[var(--text-muted)]">{job.backend} · {job.shots} shots</div>
                    </div>
                    {(job.status === 'running' || job.status === 'pending') && (
                      <button
                        onClick={(e) => handleCancelJob(e, job.job_id)}
                        className="px-1.5 py-0.5 rounded bg-red-500/20 text-red-400 text-[9px]"
                      >
                        Cancel
                      </button>
                    )}
                    {job.status === 'completed' && (
                      <button
                        onClick={(e) => handleRetrieveResult(e, job.job_id)}
                        className="px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400 text-[9px]"
                      >
                        Retrieve
                      </button>
                    )}
                  </div>
                  {job.status === 'running' && (
                    <div className="mt-1.5 h-1 bg-[var(--bg-input)] rounded-full overflow-hidden">
                      <div
                        className="h-full bg-gradient-to-r from-[var(--accent-warning)] to-[var(--accent-warning)]/70 rounded-full transition-all duration-300"
                        style={{ width: `${job.progress * 100}%` }}
                      />
                    </div>
                  )}
                  {job.error && (
                    <div className="mt-1 text-[10px] text-[var(--accent-error)] truncate">{job.error}</div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {jobs.length > 0 && (
        <div className="p-2 border-t border-[var(--border)]">
          <button
            onClick={() => clearJobs()}
            className="w-full text-[10px] text-[var(--text-muted)] hover:text-[var(--accent-error)] transition-colors"
          >
            Clear all
          </button>
        </div>
      )}
    </div>
  );
}
