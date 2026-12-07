// @ts-ignore - Node subprocess helper for Vitest real Python backend integration tests
import { spawn } from 'child_process';
// @ts-ignore
import * as fs from 'fs';
// @ts-ignore
import * as path from 'path';
// @ts-ignore
import * as readline from 'readline';

export class RealPythonBackendBridge {
  private pyProc: any = null;
  private pendingResolvers: Array<(line: string) => void> = [];
  private queue: Promise<any> = Promise.resolve();

  start(): Promise<void> {
    return new Promise((resolve, reject) => {
      const proc = (globalThis as any).process;
      const cwd = proc ? proc.cwd() : '.';
      const repoRoot = path.resolve(cwd, '..');
      const scriptPath = path.join(repoRoot, 'abirqu', 'gui', 'server_headless.py');
      const pythonCmd = proc?.env?.PYTHON || (proc?.platform === 'win32' ? 'python' : 'python3');

      this.pyProc = spawn(pythonCmd, [scriptPath], {
        cwd: repoRoot,
        env: { ...(proc?.env || {}), PYTHONPATH: repoRoot },
        stdio: ['pipe', 'pipe', 'pipe'],
      });

      const rl = readline.createInterface({ input: this.pyProc.stdout });
      let initialized = false;

      rl.on('line', (line: string) => {
        const trimmed = line.trim();
        if (!trimmed) return;
        if (!initialized) {
          try {
            const msg = JSON.parse(trimmed);
            if (msg.event === 'ready') {
              initialized = true;
              resolve();
              return;
            }
          } catch {
            // ignore non-JSON preamble
          }
        }
        const nextResolver = this.pendingResolvers.shift();
        if (nextResolver) {
          nextResolver(trimmed);
        }
      });

      this.pyProc.on('error', (err: any) => {
        if (!initialized) reject(err);
      });
      this.pyProc.stderr.on('data', () => {});
    });
  }

  stop() {
    if (this.pyProc && !this.pyProc.killed) {
      this.pyProc.kill();
      this.pyProc = null;
    }
  }

  request(payload: Record<string, any>): Promise<any> {
    const exec = () =>
      new Promise<any>((resolve, reject) => {
        if (!this.pyProc || this.pyProc.killed) {
          reject(new Error('Real Python backend process not running'));
          return;
        }
        this.pendingResolvers.push((line) => {
          try {
            const parsed = JSON.parse(line);
            if (parsed.status === 'error') {
              reject(new Error(parsed.error || 'Backend error'));
            } else {
              resolve(parsed.data !== undefined ? parsed.data : parsed);
            }
          } catch (err) {
            reject(err);
          }
        });
        this.pyProc.stdin.write(JSON.stringify(payload) + '\n');
      });

    const chained = this.queue.then(exec, exec);
    this.queue = chained.catch(() => {});
    return chained;
  }

  async invokeTauri(cmd: string, args?: any): Promise<any> {
    switch (cmd) {
      case 'start_server':
        return 'started';
      case 'stop_server':
        return 'stopped';
      case 'list_directory': {
        const proc = (globalThis as any).process;
        const repoRoot = path.resolve(proc ? proc.cwd() : '.', '..');
        const target = args?.path ? path.resolve(repoRoot, args.path) : repoRoot;
        const entries = fs
          .readdirSync(target, { withFileTypes: true })
          .map((d: any) => ({
            name: d.name,
            path: path.join(target, d.name),
            is_dir: d.isDirectory(),
            size: 0,
            extension: d.isDirectory() ? undefined : path.extname(d.name).replace(/^\./, '') || undefined,
          }))
          .sort((a: any, b: any) => {
            if (a.is_dir !== b.is_dir) return a.is_dir ? -1 : 1;
            return a.name.localeCompare(b.name);
          });
        return { path: target, entries };
      }
      case 'execute_circuit':
        return this.request({
          action: 'execute',
          circuit: args?.circuit,
          backend: args?.backend ?? 'abirqu_simulator',
          shots: args?.shots ?? 1024,
          simulator: args?.simulator ?? 'statevector',
          seed: args?.seed,
          noise: args?.noise,
          confirmed: args?.confirmed ?? false,
          simulate_locally: args?.simulateLocally ?? false,
        });
      case 'get_job_status':
        return this.request({ action: 'status', job_id: args?.jobId });
      case 'get_results':
        return this.request({ action: 'result', job_id: args?.jobId });
      case 'cancel_job':
        await this.request({ action: 'cancel', job_id: args?.jobId });
        return 'cancelled';
      case 'list_jobs': {
        const res = await this.request({ action: 'list_jobs' });
        return res.jobs || [];
      }
      case 'list_hardware': {
        const res = await this.request({ action: 'hardware' });
        return (res.hardware || []).map((h: any) => ({
          id: h.id || h.name,
          name: h.name,
          backend_type: h.type || 'simulator',
          num_qubits: h.num_qubits,
          provider: h.provider,
          status: h.status,
          queue_length: h.queue_length ?? 0,
          cost_per_shot: h.cost_per_shot ?? 0,
          verified_on_hardware: Boolean(h.verified_on_hardware),
          verification_label: h.verification_label || 'untested on hardware',
          gates: h.gates || [],
        }));
      }
      case 'provider_list':
        return this.request({ action: 'provider_list' });
      case 'provider_save_credential':
        return this.request({ action: 'provider_save_credential', provider: args?.provider, secret: args?.secret });
      case 'provider_delete_credential':
        return this.request({ action: 'provider_delete_credential', provider: args?.provider });
      case 'provider_test_connection':
        return this.request({ action: 'provider_test_connection', provider: args?.provider });
      case 'estimate_job_cost':
        return this.request({
          action: 'estimate_job_cost',
          circuit: args?.circuit,
          backend: args?.backend,
          shots: args?.shots,
        });
      case 'step_circuit':
        return this.request({
          action: 'step_circuit',
          circuit: args?.circuit,
          step: args?.step ?? 0,
          breakpoints: args?.breakpoints ?? [],
        });
      case 'simulate_noise_lab':
        return this.request({
          action: 'simulate_noise_lab',
          circuit: args?.circuit,
          noise: args?.noise ?? {},
        });
      case 'analyze_circuit':
        return this.request({
          action: 'analyze_circuit',
          circuit: args?.circuit,
          target: args?.target ?? 'ibm',
          optimization_level: args?.optimizationLevel ?? 1,
        });
      case 'list_library_circuits': {
        const res = await this.request({ action: 'library' });
        return res.builtin || [];
      }
      case 'generate_library_circuit':
        return this.request({
          action: 'generate_library_circuit',
          template_id: args?.templateId,
          params: args?.params || {},
        });
      case 'list_tutorials':
        return this.request({ action: 'list_tutorials' });
      case 'get_tutorial':
        return this.request({ action: 'get_tutorial', tutorial_id: args?.tutorialId });
      case 'run_tutorial_cell':
        return this.request({ action: 'run_tutorial_cell', code: args?.code });
      case 'check_tutorial_answer':
        return this.request({
          action: 'check_tutorial_answer',
          tutorial_id: args?.tutorialId,
          code: args?.code,
          expected_substring: args?.expectedSubstring,
        });
      case 'nl2q_generate':
        return this.request({
          action: 'nl2q_generate',
          prompt: args?.prompt,
          opt_in: args?.optIn,
          api_key: args?.apiKey,
        });
      case 'run_variational_workbench':
        return this.request({
          action: 'run_variational_workbench',
          mode: args?.mode ?? 'vqe',
          seed: args?.seed ?? 42,
          max_iter: args?.maxIter ?? 20,
          optimizer: args?.optimizer ?? 'Parameter-Shift',
        });
      default:
        return this.request({ action: cmd, ...(args || {}) });
    }
  }
}
