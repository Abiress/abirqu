import { invoke } from '@tauri-apps/api/core';

export interface GateData {
  name: string;
  qubits: number[];
  params?: number[];
}

export interface CircuitData {
  num_qubits: number;
  gates: GateData[];
}

export interface JobInfo {
  job_id: string;
  status: string;
  backend: string;
  shots: number;
  simulator?: string;
  seed?: number;
  execution_mode?: string;
  requested_backend?: string;
  result: any;
  progress: number;
  error?: string;
}

export interface HardwareInfo {
  id?: string;
  name: string;
  backend_type: string;
  num_qubits: number;
  provider: string;
  status: string;
  queue_length?: number;
  cost_per_shot?: number;
  verified_on_hardware?: boolean;
  verification_label?: string;
  gates: string[];
}

export interface ProviderInfo {
  provider: string;
  has_credentials: boolean;
  masked_secret: string;
  storage_backend: string;
  status: string;
  backend_count: number;
  queue_length: number;
  verified_on_hardware: boolean;
}

export interface JobCostEstimate {
  shots: number;
  cost_per_shot: number;
  total_cost: number;
  estimated_time_us: number;
  backend: string;
  backend_type: string;
  queue_length: number;
  verified_on_hardware: boolean;
  requires_confirmation: boolean;
}

export interface CircuitTemplate {
  template_id: string;
  name: string;
  description: string;
  category: string;
  num_qubits: number;
  depth: number;
  gates: GateData[];
  tags: string[];
  difficulty: string;
  explanation?: string;
  expected_result?: string;
  parameterizable?: boolean;
  param_defaults?: Record<string, any>;
}

export interface TutorialSummary {
  id: string;
  index: number;
  filename: string;
  title: string;
  cell_count: number;
}

export interface TutorialDetail {
  id: string;
  title: string;
  markdown: string;
  cells: Array<{ cell_index: number; code: string }>;
  check_prompt: string;
}

export interface CircuitAnalysisMetrics {
  num_qubits: number;
  depth: number;
  total_gates: number;
  single_qubit_gates: number;
  two_qubit_gates: number;
  gate_counts: Record<string, number>;
  critical_path: Array<{
    index: number;
    name: string;
    qubits: number[];
    layer: number;
  }>;
  estimated_time_ns: number;
  gates: GateData[];
}

export const api = {
  startServer: () => invoke<string>('start_server'),
  stopServer: () => invoke<string>('stop_server'),

  compileCircuit: (circuit: CircuitData, backend?: string) =>
    invoke<any>('compile_circuit', { circuit, backend }),

  executeCircuit: (
    circuit: CircuitData,
    backend?: string,
    shots?: number,
    noise?: { depolarizing: number; amplitudeDamping: number; phaseDamping: number; readoutError: number; enabled: boolean },
    simulator?: string,
    seed?: number,
    confirmed?: boolean,
    simulateLocally?: boolean
  ) =>
    invoke<JobInfo>('execute_circuit', { circuit, backend, shots, noise, simulator, seed, confirmed, simulateLocally }),

  getJobStatus: (jobId: string) =>
    invoke<JobInfo>('get_job_status', { jobId }),

  getResults: (jobId: string) =>
    invoke<any>('get_results', { jobId }),

  cancelJob: (jobId: string) =>
    invoke<string>('cancel_job', { jobId }),

  stepCircuit: (circuit: CircuitData, step: number, breakpoints?: number[]) =>
    invoke<{
      step: number;
      total_steps: number;
      current_gate?: GateData;
      next_gate?: GateData;
      hit_breakpoint: boolean;
      amplitudes: Array<{
        basis: string;
        real: number;
        imag: number;
        magnitude: number;
        phase: number;
        probability: number;
      }>;
      bloch_vectors: Array<{
        qubit: number;
        x: number;
        y: number;
        z: number;
        purity: number;
        entanglement: number;
      }>;
      density_matrix?: Array<
        Array<{
          real: number;
          imag: number;
          magnitude: number;
          phase: number;
        }>
      > | null;
      probabilities: Record<string, number>;
      success: boolean;
    }>('step_circuit', { circuit, step, breakpoints }),

  simulateNoiseLab: (
    circuit: CircuitData,
    noise: { depolarizing: number; amplitudeDamping: number; phaseDamping: number; readoutError: number; enabled?: boolean }
  ) =>
    invoke<{
      tvd: number;
      ideal_distribution: Record<string, number>;
      noisy_distribution: Record<string, number>;
      calibration: {
        gate_fidelity: number;
        readout_fidelity: number;
        purity_retention: number;
        depolarizing: number;
        amplitude_damping: number;
        phase_damping: number;
        readout_error: number;
      };
      success: boolean;
    }>('simulate_noise_lab', { circuit, noise }),

  analyzeCircuit: (
    circuit: CircuitData,
    target: string = 'ibm',
    optimizationLevel: number = 1
  ) =>
    invoke<{
      target: string;
      optimization_level: number;
      native_gates: string[];
      coupling_map: {
        target: string;
        topology: string;
        num_qubits: number;
        edges: [number, number][];
      };
      before: CircuitAnalysisMetrics;
      after: CircuitAnalysisMetrics;
      diff: {
        depth_delta: number;
        total_gates_delta: number;
        two_qubit_delta: number;
        time_ns_delta: number;
        gate_count_diff: Record<string, number>;
      };
      success: boolean;
    }>('analyze_circuit', { circuit, target, optimizationLevel }),

  listJobs: () => invoke<JobInfo[]>('list_jobs'),

  listHardware: () => invoke<HardwareInfo[]>('list_hardware'),

  listProviders: () =>
    invoke<{ providers: ProviderInfo[]; storage_backend: string; ephemeral_warning?: string | null }>('provider_list'),

  saveProviderCredential: (provider: string, secret: string) =>
    invoke<{
      provider: string;
      saved: boolean;
      masked_secret: string;
      storage_backend: string;
      ephemeral_warning?: string | null;
    }>('provider_save_credential', { provider, secret }),

  deleteProviderCredential: (provider: string) =>
    invoke<{ provider: string; deleted: boolean }>('provider_delete_credential', { provider }),

  testProviderConnection: (provider: string) =>
    invoke<{
      provider: string;
      connected: boolean;
      verified?: boolean;
      status: string;
      latency_ms?: number;
      backends?: string[];
      message?: string;
    }>('provider_test_connection', { provider }),

  estimateJobCost: (circuit: CircuitData, backend: string, shots: number) =>
    invoke<JobCostEstimate>('estimate_job_cost', { circuit, backend, shots }),

  listLibraryCircuits: () => invoke<CircuitTemplate[]>('list_library_circuits'),

  generateLibraryCircuit: (templateId: string, params: Record<string, any>) =>
    invoke<CircuitData & { expected_result?: string }>('generate_library_circuit', { templateId, params }),

  listTutorials: () => invoke<{ tutorials: TutorialSummary[]; total: number }>('list_tutorials'),

  getTutorial: (tutorialId: string) => invoke<TutorialDetail>('get_tutorial', { tutorialId }),

  runTutorialCell: (code: string) =>
    invoke<{ success: boolean; stdout: string; stderr: string; duration_ms: number }>('run_tutorial_cell', { code }),

  checkTutorialAnswer: (tutorialId: string, code: string, expectedSubstring?: string) =>
    invoke<{ tutorial_id: string; passed: boolean; feedback: string; stdout: string }>('check_tutorial_answer', {
      tutorialId,
      code,
      expectedSubstring,
    }),

  nl2qGenerate: (prompt: string, optIn: boolean, apiKey: string = '', mode: 'template_matcher' | 'llm' = 'template_matcher') =>
    invoke<{
      label: string;
      ai_generated: boolean;
      mode?: string;
      auto_executed: boolean;
      prompt: string;
      summary: string;
      circuit: CircuitData;
      success: boolean;
    }>('nl2q_generate', { prompt, optIn, apiKey, mode }),

  runVariationalWorkbench: (
    mode: 'vqe' | 'qaoa',
    seed: number,
    maxIter: number = 20,
    optimizer: string = 'Parameter-Shift'
  ) =>
    invoke<{
      mode: string;
      optimizer: string;
      seed: number;
      history: Array<{ iteration: number; energy: number; params: number[] }>;
      sweep: Array<{ theta: number; energy: number }>;
      landscape: { x_vals: number[]; y_vals: number[]; z_grid: number[][] };
      best_energy: number;
      best_params: number[];
      success: boolean;
    }>('run_variational_workbench', { mode, seed, maxIter, optimizer }),

  loadCircuitFromLibrary: (templateId: string) =>
    invoke<CircuitData>('load_circuit_from_library', { templateId }),

  getServerStats: () => invoke<any>('get_server_stats'),

  saveCircuitToLibrary: (template: CircuitTemplate) =>
    invoke<string>('save_circuit_to_library', { template }),

  convertCircuit: (circuit: CircuitData, target: string) =>
    invoke<any>('convert_circuit', { circuit, target }),

  runQiskit: (circuit: CircuitData, shots?: number) =>
    invoke<any>('run_qiskit', { circuit, shots }),

  runCirq: (circuit: CircuitData, shots?: number) =>
    invoke<any>('run_cirq', { circuit, shots }),

  runOqtopus: (circuit: CircuitData, shots?: number) =>
    invoke<any>('run_oqtopus', { circuit, shots }),

  runDwave: (circuit: CircuitData, shots?: number) =>
    invoke<any>('run_dwave', { circuit, shots }),

  exportCircuit: (circuit: CircuitData, format: string, results?: any) =>
    invoke<any>('export_circuit', { circuit, format, results }),

  getFrameworks: () =>
    invoke<Record<string, { installed: boolean; version: string }>>('get_frameworks'),

  // ─── Domain modules (real abirqu SDK calls — see domain_handlers.py) ───

  runChemistryVQE: (params: ChemistryVQEParams) =>
    invoke<ChemistryVQEResult>('run_chemistry_vqe', { params }),

  runQECCycle: (params: QECCycleParams) =>
    invoke<QECCycleResult>('run_qec_cycle', { params }),

  runQECDistill: (params: QECDistillParams) =>
    invoke<QECDistillResult>('run_qec_distill', { params }),

  runQCommBB84: (params: BB84Params) =>
    invoke<BB84Result>('run_qcomm_bb84', { params }),

  runPQCKeygen: (params: { scheme?: string; security_level?: number } = {}) =>
    invoke<PQCKeygenResult>('run_pqc_keygen', { params }),

  runPQCAssess: (params: Record<string, never> = {}) =>
    invoke<PQCAssessResult>('run_pqc_assess', { params }),

  runQec: (params: any) => invoke<any>('run_qec', { params }),
  runQkd: (params: any) => invoke<any>('run_qkd', { params }),
  runChemistry: (params: any) => invoke<any>('run_chemistry', { params }),
  runShor: (params: any) => invoke<any>('run_shor', { params }),
  runGrover: (params: any) => invoke<any>('run_grover', { params }),
  runHhl: (params: any) => invoke<any>('run_hhl', { params }),
  runQpinn: (params: any) => invoke<any>('run_qpinn', { params }),
  runCrypto: (params: any) => invoke<any>('run_crypto', { params }),
  runAgentic: (params: any) => invoke<any>('run_agentic', { params }),
  askQuantum: (params: any) => invoke<any>('ask_quantum', { params }),
};

// ─── Domain module types ───────────────────────────────────────────────

export interface ChemistryVQEParams {
  molecule?: 'H2' | 'LiH' | 'H2O';
  basis?: string;
  ansatz?: 'uccsd' | 'hardware_efficient';
  mapper?: 'jordan_wigner' | 'bravyi_kitaev' | 'parity';
  optimizer?: string;
  max_iterations?: number;
  shots?: number;
}
export interface ChemistryVQEResult {
  molecule: string;
  basis: string;
  ansatz: string;
  mapper: string;
  n_electrons: number;
  n_orbitals: number;
  energy: number;
  classical_energy: number;
  error: number;
  n_qubits: number;
  n_parameters: number;
  convergence: number[];
}

export interface QECCycleParams {
  code?: 'repetition' | 'bit_flip' | 'phase_flip' | 'shor' | 'steane' | 'surface';
  decoder?: 'lookup' | 'mwpm';
  logical_state?: 0 | 1;
  error_qubits?: number[];
  size?: number;
}
export interface QECCycleResult {
  code: string;
  decoder: string;
  logical_state: number;
  n_physical_qubits: number;
  injected_error_qubits: number[];
  syndrome: number[];
  correction: number[];
  corrected_successfully: boolean;
  overhead: Record<string, number>;
}

export interface QECDistillParams {
  state_type?: 't' | 'h';
  rounds?: number;
  initial_fidelity?: number;
}
export interface QECDistillResult {
  state_type: string;
  rounds: number;
  output_count: number;
  fidelity: number;
  success: boolean;
}

export interface BB84Params {
  distance_km?: number;
  num_bits?: number;
  fiber_loss_db_km?: number;
  detector_efficiency?: number;
  dark_count_rate?: number;
  misalignment?: number;
  seed?: number;
}
export interface BB84Result {
  distance_km: number;
  channel_transmission: number;
  surviving_pulses: number;
  error_rate: number;
  key_rate: number;
  final_key_length: number;
  secure: boolean;
}

export interface PQCKeygenResult {
  scheme: string;
  public_key_shape: number[];
  secret_key_shape: number[];
  public_key_preview: number[][];
}
export interface PQCAssessResult {
  algorithm: string;
  security_level: string;
  parameters: Record<string, number>;
  grover_attack: { complexity: string; feasible: boolean; quantum_speedup: string };
  quantum_bkz: { complexity: string; feasible: boolean };
  recommendation: string;
}

// ─── OSINT / Graph Optimization ───────────────────────────────────────
export interface OsintGraphParams {
  problem?: string;
  nodes?: number;
  edge_density?: number;
  edges?: [number, number][];
}
export interface OsintGraphResult {
  problem: string;
  num_nodes: number;
  num_edges: number;
  edges: [number, number][];
  cut_value: number;
  partition: string;
  best_state: string;
  hamiltonian_terms: number;
}
export async function runOsintGraph(
  params: OsintGraphParams,
): Promise<OsintGraphResult> {
  return invoke('run_osint_graph', { params });
}

// ─── CV-QKD ───────────────────────────────────────────────────────────
export interface CVQKDParams {
  num_symbols?: number;
  modulation_variance?: number;
  excess_noise?: number;
  transmittance?: number;
}
export interface CVQKDResult {
  excess_noise: number;
  channel_transmittance: number;
  mutual_information: number;
  secret_key_rate: number;
  final_key_length: number;
  secure: boolean;
}
export async function runCVQKD(params: CVQKDParams): Promise<CVQKDResult> {
  return invoke('run_qcomm_cvqkd', { params });
}

// ─── DI-QKD ───────────────────────────────────────────────────────────
export interface DIQKDParams {
  num_rounds?: number;
  noise_level?: number;
  detection_efficiency?: number;
}
export interface DIQKDResult {
  bell_violation: number;
  chsh_parameter: number;
  key_rate: number;
  error_rate: number;
  secure: boolean;
  final_key_length: number;
}
export async function runDIQKD(params: DIQKDParams): Promise<DIQKDResult> {
  return invoke('run_qcomm_diqkd', { params });
}

// ─── Satellite QKD ────────────────────────────────────────────────────
export interface SatelliteQKDParams {
  altitude_km?: number;
  elevation_deg?: number;
  atmospheric_transmission?: number;
  num_pulses?: number;
  detector_efficiency?: number;
}
export interface SatelliteQKDResult {
  distance_km: number;
  channel_loss_db: number;
  detection_rate: number;
  qber: number;
  key_rate: number;
  key_length: number;
  within_key_rate_bound: boolean;
  planning_estimate_viable: boolean;
  planning_estimate_only: boolean;
  simulation_only?: boolean;
  unvalidated_against_mission?: boolean;
}
export async function runSatelliteQKD(
  params: SatelliteQKDParams,
): Promise<SatelliteQKDResult> {
  return invoke('run_qcomm_satellite', { params });
}

// ─── Quantum Repeater ─────────────────────────────────────────────────
export interface RepeaterParams {
  total_distance_km?: number;
  num_segments?: number;
}
export interface RepeaterResult {
  total_distance_km: number;
  num_segments: number;
  end_to_end_fidelity: number;
  key_rate: number;
  key_length: number;
  latency_ms: number;
}
export async function runRepeater(params: RepeaterParams): Promise<RepeaterResult> {
  return invoke('run_qcomm_repeater', { params });
}

// ─── Quantum Network ──────────────────────────────────────────────────
export interface NetworkParams {
  topology?: string;
  num_nodes?: number;
  distance_km?: number;
}
export interface NetworkResult {
  topology: string;
  num_nodes: number;
  total_key_rate: number;
  average_fidelity: number;
  num_paths: number;
}
export async function runNetwork(params: NetworkParams): Promise<NetworkResult> {
  return invoke('run_qcomm_network', { params });
}

// ─── Circuit Encryption ───────────────────────────────────────────────
export interface CircuitEncryptParams {
  circuit_data: { num_qubits: number; gates: any[] };
}
export interface CircuitEncryptResult {
  ciphertext: string;
  encapsulation?: string;
  nonce: string;
  digest: string;
  algorithm: string;
  key_id: string;
  key: string;
}
export async function runCircuitEncrypt(
  params: CircuitEncryptParams,
): Promise<CircuitEncryptResult> {
  return invoke('run_circuit_encrypt', { params });
}

export interface CircuitDecryptParams {
  ciphertext: string;
  encapsulation?: string;
  nonce: string;
  digest: string;
  algorithm?: string;
  key_id?: string;
  key: string;
}
export interface CircuitDecryptResult {
  success: boolean;
  num_qubits?: number;
  num_gates?: number;
  error?: string;
}
export async function runCircuitDecrypt(
  params: CircuitDecryptParams,
): Promise<CircuitDecryptResult> {
  return invoke('run_circuit_decrypt', { params });
}

// ─── Plugins ──────────────────────────────────────────────────────────
export interface PluginInfo {
  name: string;
  version: string;
  description?: string;
  tags?: string[];
  downloads?: number;
  installed?: boolean;
}
export interface PluginListResult {
  installed: PluginInfo[];
  marketplace: PluginInfo[];
}
export async function runPluginList(): Promise<PluginListResult> {
  return invoke('run_plugin_list', { params: {} });
}

// ─── TTN Simulator ─────────────────────────────────────────────────────
export interface TTNCircuit {
  num_qubits: number;
  gates: { name: string; qubits: number[]; params?: number[] }[];
}
export interface TTNResult {
  counts: Record<string, number>;
  n_qubits: number;
  simulator: string;
}
export async function runTTN(circuit: TTNCircuit, shots?: number): Promise<TTNResult> {
  return invoke('run_ttn', { params: { circuit, shots: shots || 1024 } });
}

// ─── Auto-differentiation ──────────────────────────────────────────────
export interface AutoDiffResult {
  method: string;
  gradients: number[];
  circuit_evals: number;
  n_params: number;
}
export async function runAutoDiff(
  method: string,
  n_qubits?: number,
  n_params?: number,
): Promise<AutoDiffResult> {
  return invoke('run_autodiff', { params: { method, n_qubits: n_qubits || 2, n_params: n_params || 4 } });
}

// ─── Dynamical Decoupling ──────────────────────────────────────────────
export interface DDResult {
  sequence_type: string;
  original_depth: number;
  scheduled_depth: number;
  pulses_inserted: number;
  is_identity: boolean;
}
export async function runDD(
  sequence_type: string,
  n_qubits?: number,
  idle_qubit?: number,
): Promise<DDResult> {
  return invoke('run_dd', { params: { sequence_type, n_qubits: n_qubits || 2, idle_qubit: idle_qubit || 0 } });
}

// ─── Distributed Simulation ────────────────────────────────────────────
export interface DistributedResult {
  counts: Record<string, number>;
  n_workers: number;
  n_qubits: number;
}
export async function runDistributed(
  n_workers?: number,
  n_qubits?: number,
  shots?: number,
): Promise<DistributedResult> {
  return invoke('run_distributed', { params: { n_workers: n_workers || 2, n_qubits: n_qubits || 4, shots: shots || 1024 } });
}

// ─── Job Queue Status ──────────────────────────────────────────────────
export interface JobQueueResult {
  costs: Record<string, any>;
  queue_depth: number;
}
export async function jobQueueStatus(): Promise<JobQueueResult> {
  return invoke('job_queue_status', { params: {} });
}

// ─── ML Transpiler ─────────────────────────────────────────────────────
export interface MLTranspileResult {
  original_gates: number;
  optimized_gates: number;
  original_depth: number;
  optimized_depth: number;
  method: string;
}
export async function runMLTranspile(n_qubits?: number, depth?: number): Promise<MLTranspileResult> {
  return invoke('run_ml_transpile', { params: { n_qubits: n_qubits || 4, depth: depth || 3 } });
}

// ─── MCP Server ────────────────────────────────────────────────────────
export interface MCPCallResult {
  tool: string;
  result: any;
}
export async function runMCP(tool: string, args?: Record<string, any>): Promise<MCPCallResult> {
  return invoke('run_mcp', { params: { tool, args: args || {} } });
}

// ─── Quantum Copilot ───────────────────────────────────────────────────
export interface CopilotResult {
  action: string;
  description?: string;
  n_qubits?: number;
  n_gates?: number;
  gates?: { name: string; qubits: number[] }[];
  explanation?: string;
  suggestions?: string[];
}
export async function runCopilot(
  description: string,
  action?: string,
): Promise<CopilotResult> {
  return invoke('run_copilot', { params: { description, action: action || 'generate' } });
}

// ─── Resource Estimation ───────────────────────────────────────────────
export interface ResourceEstimateResult {
  algorithm: string;
  estimate: any;
  overhead: any;
}
export async function runResourceEstimate(
  algorithm: string,
  n_qubits?: number,
  code_distance?: number,
): Promise<ResourceEstimateResult> {
  return invoke('run_resource_estimate', { params: { algorithm, n_qubits: n_qubits || 8, code_distance: code_distance || 3 } });
}

// ─── Benchpress ────────────────────────────────────────────────────────
export interface BenchpressResult {
  category: string;
  total_benchmarks: number;
  results: any;
}
export async function runBenchpress(category?: string): Promise<BenchpressResult> {
  return invoke('run_benchpress', { params: { category: category || 'circuit_construction' } });
}

// ─── Directory Listing ──────────────────────────────────────────────
export interface DirEntry {
  name: string;
  path: string;
  is_dir: boolean;
  size: number;
  extension?: string;
}
export interface DirListResult {
  path: string;
  entries: DirEntry[];
}
export async function listDirectory(path?: string): Promise<DirListResult> {
  return invoke('list_directory', { path });
}
