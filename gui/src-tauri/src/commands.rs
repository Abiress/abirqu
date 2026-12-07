use crate::python::PythonBridge;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::fs;
use std::path::PathBuf;
use tauri::State;

#[derive(Debug, Serialize, Deserialize)]
pub struct CircuitData {
    pub num_qubits: u32,
    pub gates: Vec<GateData>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct GateData {
    pub name: String,
    pub qubits: Vec<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub params: Option<Vec<f64>>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct JobInfo {
    pub job_id: String,
    pub status: String,
    pub backend: String,
    pub simulator: String,
    pub execution_mode: String,
    pub requested_backend: Option<String>,
    pub shots: u32,
    pub result: Option<Value>,
    pub progress: f64,
    pub error: Option<String>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct HardwareInfo {
    pub id: String,
    pub name: String,
    pub backend_type: String,
    pub num_qubits: u32,
    pub provider: String,
    pub status: String,
    pub queue_length: u32,
    pub cost_per_shot: f64,
    pub verified_on_hardware: bool,
    pub verification_label: String,
    pub gates: Vec<String>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct CircuitTemplate {
    pub template_id: String,
    pub name: String,
    pub description: String,
    pub category: String,
    pub num_qubits: u32,
    pub depth: u32,
    pub gates: Vec<GateData>,
    pub tags: Vec<String>,
    pub difficulty: String,
    pub explanation: Option<String>,
    pub expected_result: Option<String>,
    pub parameterizable: Option<bool>,
    pub param_defaults: Option<Value>,
}

fn send_request(bridge: &PythonBridge, action: &str, extra: Value) -> Result<Value, String> {
    let mut request = json!({ "action": action });
    if let Some(obj) = extra.as_object() {
        if let Some(req) = request.as_object_mut() {
            for (k, v) in obj {
                req.insert(k.clone(), v.clone());
            }
        }
    }
    bridge.request(&request)
}

fn parse_job(data: &Value) -> JobInfo {
    JobInfo {
        job_id: data["job_id"].as_str().unwrap_or("").to_string(),
        status: data["status"].as_str().unwrap_or("pending").to_string(),
        backend: data["backend"].as_str().unwrap_or("").to_string(),
        simulator: data["simulator"].as_str().unwrap_or("statevector").to_string(),
        execution_mode: data["execution_mode"].as_str().unwrap_or("simulator").to_string(),
        requested_backend: data["requested_backend"].as_str().map(|s| s.to_string()),
        shots: data["shots"].as_u64().unwrap_or(1024) as u32,
        result: data.get("result").cloned(),
        progress: data["progress"].as_f64().unwrap_or(0.0),
        error: data["error"].as_str().map(|s| s.to_string()),
    }
}

fn parse_hardware(data: &Value) -> HardwareInfo {
    HardwareInfo {
        id: data["id"].as_str().unwrap_or_else(|| data["name"].as_str().unwrap_or("")).to_string(),
        name: data["name"].as_str().unwrap_or("").to_string(),
        backend_type: data["type"].as_str().unwrap_or("simulator").to_string(),
        num_qubits: data["num_qubits"].as_u64().unwrap_or(0) as u32,
        provider: data["provider"].as_str().unwrap_or("").to_string(),
        status: data["status"].as_str().unwrap_or("online").to_string(),
        queue_length: data["queue_length"].as_u64().unwrap_or(0) as u32,
        cost_per_shot: data["cost_per_shot"].as_f64().unwrap_or(0.0),
        verified_on_hardware: data["verified_on_hardware"].as_bool().unwrap_or(false),
        verification_label: data["verification_label"].as_str().unwrap_or("untested on hardware").to_string(),
        gates: data["gates"]
            .as_array()
            .map(|a| a.iter().map(|g| g.as_str().unwrap_or("").to_string()).collect())
            .unwrap_or_default(),
    }
}

fn parse_template(data: &Value) -> CircuitTemplate {
    CircuitTemplate {
        template_id: data["template_id"].as_str().unwrap_or("").to_string(),
        name: data["name"].as_str().unwrap_or("").to_string(),
        description: data["description"].as_str().unwrap_or("").to_string(),
        category: data["category"].as_str().unwrap_or("").to_string(),
        num_qubits: data["num_qubits"].as_u64().unwrap_or(0) as u32,
        depth: data["depth"].as_u64().unwrap_or(0) as u32,
        gates: data["gates"]
            .as_array()
            .map(|a| a.iter().map(|g| GateData {
                name: g["name"].as_str().unwrap_or("").to_string(),
                qubits: g["qubits"].as_array()
                    .map(|a| a.iter().map(|q| q.as_u64().unwrap_or(0) as u32).collect())
                    .unwrap_or_default(),
                params: g["params"].as_array()
                    .map(|a| a.iter().map(|p| p.as_f64().unwrap_or(0.0)).collect()),
            }).collect())
            .unwrap_or_default(),
        tags: data["tags"].as_array()
            .map(|a| a.iter().map(|t| t.as_str().unwrap_or("").to_string()).collect())
            .unwrap_or_default(),
        difficulty: data["difficulty"].as_str().unwrap_or("beginner").to_string(),
        explanation: data["explanation"].as_str().map(|s| s.to_string()),
        expected_result: data["expected_result"].as_str().map(|s| s.to_string()),
        parameterizable: data["parameterizable"].as_bool(),
        param_defaults: data.get("param_defaults").cloned(),
    }
}

// ─── Commands ────────────────────────────────────────────────

#[tauri::command]
pub async fn start_server(bridge: State<'_, PythonBridge>) -> Result<String, String> {
    bridge.start().map(|_| "started".to_string())
}

#[tauri::command]
pub async fn stop_server(bridge: State<'_, PythonBridge>) -> Result<String, String> {
    bridge.stop().map(|_| "stopped".to_string())
}

#[tauri::command]
pub async fn compile_circuit(
    bridge: State<'_, PythonBridge>,
    circuit: CircuitData,
    backend: Option<String>,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "compile", json!({
        "circuit": circuit,
        "backend": backend.unwrap_or_else(|| "abirqu_simulator".to_string()),
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn execute_circuit(
    bridge: State<'_, PythonBridge>,
    circuit: CircuitData,
    backend: Option<String>,
    simulator: Option<String>,
    shots: Option<u32>,
    seed: Option<u64>,
    noise: Option<Value>,
    confirmed: Option<bool>,
    simulate_locally: Option<bool>,
) -> Result<JobInfo, String> {
    let mut params = json!({
        "circuit": circuit,
        "backend": backend.unwrap_or_else(|| "abirqu_simulator".to_string()),
        "simulator": simulator.unwrap_or_else(|| "statevector".to_string()),
        "shots": shots.unwrap_or(1024),
        "confirmed": confirmed.unwrap_or(false),
        "simulate_locally": simulate_locally.unwrap_or(false),
    });
    if let Some(s) = seed {
        if let Some(obj) = params.as_object_mut() {
            obj.insert("seed".to_string(), json!(s));
        }
    }
    if let Some(noise_cfg) = noise {
        if let Some(obj) = params.as_object_mut() {
            obj.insert("noise".to_string(), noise_cfg);
        }
    }
    let resp = send_request(&bridge, "execute", params)?;
    let data = extract_data(resp)?;
    Ok(parse_job(&data))
}

#[tauri::command]
pub async fn step_circuit(
    bridge: State<'_, PythonBridge>,
    circuit: CircuitData,
    step: u32,
    breakpoints: Option<Vec<u32>>,
) -> Result<Value, String> {
    let params = json!({
        "circuit": circuit,
        "step": step,
        "breakpoints": breakpoints.unwrap_or_default(),
    });
    let resp = send_request(&bridge, "step_circuit", params)?;
    extract_data(resp)
}

#[tauri::command]
pub async fn simulate_noise_lab(
    bridge: State<'_, PythonBridge>,
    circuit: CircuitData,
    noise: Value,
) -> Result<Value, String> {
    let params = json!({
        "circuit": circuit,
        "noise": noise,
    });
    let resp = send_request(&bridge, "simulate_noise_lab", params)?;
    extract_data(resp)
}

#[tauri::command]
pub async fn analyze_circuit(
    bridge: State<'_, PythonBridge>,
    circuit: CircuitData,
    target: Option<String>,
    optimization_level: Option<u32>,
) -> Result<Value, String> {
    let params = json!({
        "circuit": circuit,
        "target": target.unwrap_or_else(|| "ibm".to_string()),
        "optimization_level": optimization_level.unwrap_or(1),
    });
    let resp = send_request(&bridge, "analyze_circuit", params)?;
    extract_data(resp)
}

#[tauri::command]
pub async fn get_job_status(
    bridge: State<'_, PythonBridge>,
    job_id: String,
) -> Result<JobInfo, String> {
    let resp = send_request(&bridge, "status", json!({ "job_id": job_id }))?;
    let data = extract_data(resp)?;
    Ok(parse_job(&data))
}

#[tauri::command]
pub async fn get_results(
    bridge: State<'_, PythonBridge>,
    job_id: String,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "result", json!({ "job_id": job_id }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn cancel_job(
    bridge: State<'_, PythonBridge>,
    job_id: String,
) -> Result<String, String> {
    let resp = send_request(&bridge, "cancel", json!({ "job_id": job_id }))?;
    extract_data(resp).map(|_| "cancelled".to_string())
}

#[tauri::command]
pub async fn list_jobs(
    bridge: State<'_, PythonBridge>,
) -> Result<Vec<JobInfo>, String> {
    let resp = send_request(&bridge, "list_jobs", json!({}))?;
    let data = extract_data(resp)?;
    Ok(data["jobs"].as_array()
        .map(|a| a.iter().map(parse_job).collect())
        .unwrap_or_default())
}

#[tauri::command]
pub async fn list_hardware(
    bridge: State<'_, PythonBridge>,
) -> Result<Vec<HardwareInfo>, String> {
    let resp = send_request(&bridge, "hardware", json!({}))?;
    let data = extract_data(resp)?;
    Ok(data["hardware"].as_array()
        .map(|a| a.iter().map(parse_hardware).collect())
        .unwrap_or_default())
}

#[tauri::command]
pub async fn provider_list(bridge: State<'_, PythonBridge>) -> Result<Value, String> {
    let resp = send_request(&bridge, "provider_list", json!({}))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn provider_save_credential(
    bridge: State<'_, PythonBridge>,
    provider: String,
    secret: String,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "provider_save_credential", json!({
        "provider": provider,
        "secret": secret,
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn provider_delete_credential(
    bridge: State<'_, PythonBridge>,
    provider: String,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "provider_delete_credential", json!({
        "provider": provider,
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn provider_test_connection(
    bridge: State<'_, PythonBridge>,
    provider: String,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "provider_test_connection", json!({
        "provider": provider,
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn estimate_job_cost(
    bridge: State<'_, PythonBridge>,
    circuit: CircuitData,
    backend: String,
    shots: u32,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "estimate_job_cost", json!({
        "circuit": circuit,
        "backend": backend,
        "shots": shots,
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn list_tutorials(bridge: State<'_, PythonBridge>) -> Result<Value, String> {
    let resp = send_request(&bridge, "list_tutorials", json!({}))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn get_tutorial(bridge: State<'_, PythonBridge>, tutorial_id: String) -> Result<Value, String> {
    let resp = send_request(&bridge, "get_tutorial", json!({ "tutorial_id": tutorial_id }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_tutorial_cell(bridge: State<'_, PythonBridge>, code: String) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_tutorial_cell", json!({ "code": code }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn check_tutorial_answer(
    bridge: State<'_, PythonBridge>,
    tutorial_id: String,
    code: String,
    expected_substring: Option<String>,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "check_tutorial_answer", json!({
        "tutorial_id": tutorial_id,
        "code": code,
        "expected_substring": expected_substring,
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn generate_library_circuit(
    bridge: State<'_, PythonBridge>,
    template_id: String,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "generate_library_circuit", json!({
        "template_id": template_id,
        "params": params,
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn nl2q_generate(
    bridge: State<'_, PythonBridge>,
    prompt: String,
    opt_in: bool,
    api_key: Option<String>,
    mode: Option<String>,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "nl2q_generate", json!({
        "prompt": prompt,
        "opt_in": opt_in,
        "api_key": api_key.unwrap_or_default(),
        "mode": mode.unwrap_or_else(|| "template_matcher".to_string()),
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_variational_workbench(
    bridge: State<'_, PythonBridge>,
    mode: String,
    seed: i64,
    max_iter: u32,
    optimizer: Option<String>,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_variational_workbench", json!({
        "mode": mode,
        "seed": seed,
        "max_iter": max_iter,
        "optimizer": optimizer.unwrap_or_else(|| "Parameter-Shift".to_string()),
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn list_library_circuits(
    bridge: State<'_, PythonBridge>,
) -> Result<Vec<CircuitTemplate>, String> {
    let resp = send_request(&bridge, "library", json!({}))?;
    let data = extract_data(resp)?;
    let mut templates = Vec::new();
    if let Some(arr) = data["builtin"].as_array() {
        for t in arr {
            templates.push(parse_template(t));
        }
    }
    Ok(templates)
}

#[tauri::command]
pub async fn load_circuit_from_library(
    bridge: State<'_, PythonBridge>,
    template_id: String,
) -> Result<CircuitData, String> {
    let resp = send_request(&bridge, "get_template", json!({ "template_id": template_id }))?;
    let data = extract_data(resp)?;
    Ok(CircuitData {
        num_qubits: data["num_qubits"].as_u64().unwrap_or(2) as u32,
        gates: data["gates"].as_array()
            .map(|a| a.iter().map(|g| GateData {
                name: g["name"].as_str().unwrap_or("").to_string(),
                qubits: g["qubits"].as_array()
                    .map(|a| a.iter().map(|q| q.as_u64().unwrap_or(0) as u32).collect())
                    .unwrap_or_default(),
                params: g["params"].as_array()
                    .map(|a| a.iter().map(|p| p.as_f64().unwrap_or(0.0)).collect()),
            }).collect())
            .unwrap_or_default(),
    })
}

#[tauri::command]
pub async fn save_circuit_to_library(
    bridge: State<'_, PythonBridge>,
    template: CircuitTemplate,
) -> Result<String, String> {
    let resp = send_request(&bridge, "save_template", json!({ "template": template }))?;
    extract_data(resp).map(|_| "saved".to_string())
}

#[tauri::command]
pub async fn get_server_stats(
    bridge: State<'_, PythonBridge>,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "stats", json!({}))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn convert_circuit(
    bridge: State<'_, PythonBridge>,
    circuit: CircuitData,
    target: String,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "convert", json!({
        "circuit": circuit,
        "target": target,
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_qiskit(
    bridge: State<'_, PythonBridge>,
    circuit: CircuitData,
    shots: Option<u32>,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_qiskit", json!({
        "circuit": circuit,
        "shots": shots.unwrap_or(1024),
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_cirq(
    bridge: State<'_, PythonBridge>,
    circuit: CircuitData,
    shots: Option<u32>,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_cirq", json!({
        "circuit": circuit,
        "shots": shots.unwrap_or(1024),
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_oqtopus(
    bridge: State<'_, PythonBridge>,
    circuit: CircuitData,
    shots: Option<u32>,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_oqtopus", json!({
        "circuit": circuit,
        "shots": shots.unwrap_or(1024),
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_dwave(
    bridge: State<'_, PythonBridge>,
    circuit: CircuitData,
    shots: Option<u32>,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_dwave", json!({
        "circuit": circuit,
        "shots": shots.unwrap_or(1024),
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn export_circuit(
    bridge: State<'_, PythonBridge>,
    circuit: CircuitData,
    format: String,
    results: Option<Value>,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "export", json!({
        "circuit": circuit,
        "format": format,
        "results": results.unwrap_or(json!({})),
    }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn get_frameworks(
    bridge: State<'_, PythonBridge>,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "frameworks", json!({}))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_qec(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_qec", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_qkd(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_qkd", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_chemistry(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_chemistry", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_shor(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_shor", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_grover(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_grover", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_hhl(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_hhl", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_qpinn(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_qpinn", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_crypto(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_crypto", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_agentic(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_agentic", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn ask_quantum(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "ask_quantum", json!({ "params": params }))?;
    extract_data(resp)
}

// ─── Domain module commands (Chemistry / QEC / Quantum Comm / PQC) ────────
// Each wraps a real abirqu_gui.domain_handlers function via the same
// action-dispatch JSON protocol as every other command above — see
// abirqu/gui/domain_handlers.py for the actual SDK calls being made.

#[tauri::command]
pub async fn run_chemistry_vqe(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "chemistry_vqe", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_qec_cycle(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "qec_cycle", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_qec_distill(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "qec_distill", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_qcomm_bb84(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "qcomm_bb84", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_pqc_keygen(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "pqc_keygen", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_pqc_assess(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "pqc_assess", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_osint_graph(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "osint_graph", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_qcomm_cvqkd(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "qcomm_cvqkd", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_qcomm_diqkd(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "qcomm_diqkd", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_qcomm_satellite(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "qcomm_satellite", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_qcomm_repeater(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "qcomm_repeater", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_qcomm_network(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "qcomm_network", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_circuit_encrypt(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "circuit_encrypt", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_circuit_decrypt(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "circuit_decrypt", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_plugin_list(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "plugin_list", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_ttn(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_ttn", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_autodiff(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_autodiff", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_dd(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_dd", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_distributed(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_distributed", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn job_queue_status(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "job_queue_status", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_ml_transpile(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_ml_transpile", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_mcp(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_mcp", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_copilot(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_copilot", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_resource_estimate(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_resource_estimate", json!({ "params": params }))?;
    extract_data(resp)
}

#[tauri::command]
pub async fn run_benchpress(
    bridge: State<'_, PythonBridge>,
    params: Value,
) -> Result<Value, String> {
    let resp = send_request(&bridge, "run_benchpress", json!({ "params": params }))?;
    extract_data(resp)
}

fn get_canonical_workspace_root() -> Result<PathBuf, String> {
    let cwd = std::env::current_dir().map_err(|e| format!("Failed to get current dir: {}", e))?;
    cwd.canonicalize().map_err(|e| format!("Failed to canonicalize current dir: {}", e))
}

fn resolve_in_workspace(path: Option<String>) -> Result<PathBuf, String> {
    let root = get_canonical_workspace_root()?;
    let target = match path {
        Some(ref p) if !p.trim().is_empty() => {
            let p_buf = PathBuf::from(p);
            if p_buf.components().any(|c| matches!(c, std::path::Component::ParentDir)) {
                return Err(format!("Access denied: parent directory traversal ('..') not permitted in '{}'", p));
            }
            let combined = if p_buf.is_absolute() {
                p_buf
            } else {
                root.join(p_buf)
            };

            // Walk up ancestors until we find an existing directory/file on disk
            let mut existing_ancestor = combined.clone();
            let mut trailing_parts = Vec::new();

            while !existing_ancestor.exists() {
                if let Some(file_name) = existing_ancestor.file_name() {
                    trailing_parts.push(file_name.to_os_string());
                    if let Some(parent) = existing_ancestor.parent() {
                        existing_ancestor = parent.to_path_buf();
                    } else {
                        return Err(format!("Access denied: no existing ancestor for '{}'", p));
                    }
                } else {
                    return Err(format!("Access denied: invalid path '{}'", p));
                }
            }

            // Canonicalize the existing ancestor to resolve all symlinks
            let can_ancestor = existing_ancestor
                .canonicalize()
                .map_err(|e| format!("Invalid path '{}': {}", p, e))?;

            if !can_ancestor.starts_with(&root) {
                return Err(format!("Access denied: path escapes workspace root '{}'", root.display()));
            }

            // Reassemble trailing path parts (preventing any '.' or '..')
            trailing_parts.reverse();
            let mut resolved = can_ancestor;
            for part in trailing_parts {
                let s = part.to_string_lossy();
                if s == ".." || s == "." {
                    return Err(format!("Access denied: invalid path component in '{}'", p));
                }
                resolved.push(part);
            }
            resolved
        }
        _ => root.clone(),
    };

    if !target.starts_with(&root) {
        return Err(format!("Access denied: path escapes workspace root '{}'", root.display()));
    }

    Ok(target)
}

#[tauri::command]
pub async fn list_directory(path: Option<String>) -> Result<Value, String> {
    let dir = resolve_in_workspace(path)?;

    let mut entries = Vec::new();
    match fs::read_dir(&dir) {
        Ok(rd) => {
            for entry in rd {
                if let Ok(entry) = entry {
                    let file_name = entry.file_name().to_string_lossy().to_string();
                    let metadata = entry.metadata().ok();
                    let is_dir = metadata.as_ref().map(|m| m.is_dir()).unwrap_or(false);
                    let size = metadata.as_ref().map(|m| m.len()).unwrap_or(0);
                    let ext = if is_dir {
                        None
                    } else {
                        entry.path().extension().map(|e| e.to_string_lossy().to_string())
                    };
                    entries.push(json!({
                        "name": file_name,
                        "path": entry.path().to_string_lossy(),
                        "is_dir": is_dir,
                        "size": size,
                        "extension": ext,
                    }));
                }
            }
        }
        Err(e) => return Err(format!("Failed to read directory: {}", e)),
    }

    // Sort: directories first, then alphabetically
    entries.sort_by(|a, b| {
        let a_dir = a["is_dir"].as_bool().unwrap_or(false);
        let b_dir = b["is_dir"].as_bool().unwrap_or(false);
        b_dir.cmp(&a_dir).then_with(|| a["name"].as_str().cmp(&b["name"].as_str()))
    });

    Ok(json!({
        "path": dir.to_string_lossy(),
        "entries": entries,
    }))
}

#[tauri::command]
pub async fn read_workspace_file(path: String) -> Result<String, String> {
    let file_path = resolve_in_workspace(Some(path))?;
    fs::read_to_string(&file_path).map_err(|e| format!("Failed to read file: {}", e))
}

#[tauri::command]
pub async fn write_workspace_file(path: String, content: String) -> Result<bool, String> {
    let file_path = resolve_in_workspace(Some(path))?;
    if let Some(parent) = file_path.parent() {
        fs::create_dir_all(parent).map_err(|e| format!("Failed to create parent directory: {}", e))?;
    }
    fs::write(&file_path, content).map_err(|e| format!("Failed to write file: {}", e))?;
    Ok(true)
}

fn extract_data(resp: Value) -> Result<Value, String> {
    if resp["status"] == "ok" {
        Ok(resp["data"].clone())
    } else {
        Err(resp["error"].as_str().unwrap_or("Unknown error").to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::Path;

    #[test]
    fn resolve_in_workspace_blocks_traversal_and_allows_nested_paths() {
        let root = get_canonical_workspace_root().expect("canonical workspace root");

        // Relative valid file inside workspace (even if not yet created)
        let ok_path = resolve_in_workspace(Some("target/test_nonexistent_circuit.py".to_string()))
            .expect("nested non-existent workspace path should resolve");
        assert!(ok_path.starts_with(&root));

        // Traversal and outside-workspace absolute paths must be denied
        assert!(resolve_in_workspace(Some("../../etc/passwd".to_string())).is_err());
        assert!(resolve_in_workspace(Some("target/nonexistent_dir/../escape.txt".to_string())).is_err());
        let outside = std::env::temp_dir().join("outside_abirqu_test.txt");
        assert!(resolve_in_workspace(Some(outside.to_string_lossy().to_string())).is_err());
    }

    #[cfg(unix)]
    #[test]
    fn resolve_in_workspace_blocks_escaping_symlink() {
        use std::os::unix::fs::symlink;
        let root = get_canonical_workspace_root().expect("canonical workspace root");
        let scratch = root.join("target").join("test_symlink_guard");
        let _ = fs::remove_dir_all(&scratch);
        fs::create_dir_all(&scratch).unwrap();

        let escape_link = scratch.join("escape_tmp");
        symlink("/tmp", &escape_link).unwrap();
        let res = resolve_in_workspace(Some(escape_link.join("secret.txt").to_string_lossy().to_string()));
        let _ = fs::remove_dir_all(&scratch);
        assert!(res.is_err(), "symlink pointing outside workspace must be rejected");
    }

    #[tokio::test]
    async fn workspace_file_commands_roundtrip() {
        let root = get_canonical_workspace_root().expect("canonical workspace root");
        let test_rel_dir = "target/test_rust_cmds";
        let test_rel_file = "target/test_rust_cmds/bell.py";
        let _ = fs::remove_dir_all(root.join(test_rel_dir));

        let written = write_workspace_file(test_rel_file.to_string(), "print('bell')\n".to_string())
            .await
            .expect("write_workspace_file should succeed");
        assert!(written);

        let listing = list_directory(Some(test_rel_dir.to_string()))
            .await
            .expect("list_directory should succeed");
        let entries = listing["entries"].as_array().expect("entries array");
        assert!(entries.iter().any(|e| e["name"] == "bell.py"));

        let read_back = read_workspace_file(test_rel_file.to_string())
            .await
            .expect("read_workspace_file should succeed");
        assert_eq!(read_back, "print('bell')\n");

        let _ = fs::remove_dir_all(root.join(test_rel_dir));
    }

    #[test]
    fn python_bridge_live_ipc_and_hardware_guard_roundtrip() {
        let bridge = PythonBridge::new();
        bridge.start().expect("PythonBridge should start live server_headless");

        // 1. Real compile action
        let comp = bridge
            .request(&json!({
                "action": "compile",
                "bypass_cache": true,
                "circuit": {
                    "num_qubits": 2,
                    "gates": [
                        {"name": "H", "qubits": [0]},
                        {"name": "CNOT", "qubits": [0, 1]}
                    ]
                }
            }))
            .expect("compile request");
        assert_eq!(comp["status"], "ok");
        assert_eq!(comp["data"]["compiled"], true);

        // 2. Real backend submission without simulate_locally must fail cleanly
        let blocked = bridge
            .request(&json!({
                "action": "execute",
                "backend": "ionq_aria",
                "shots": 64,
                "confirmed": true,
                "circuit": {"num_qubits": 2, "gates": [{"name": "H", "qubits": [0]}]}
            }))
            .expect("execute request returns JSON error envelope");
        assert_eq!(blocked["status"], "error");
        assert!(blocked["error"].as_str().unwrap_or("").contains("LIVE_HARDWARE_UNAVAILABLE"));

        // 3. Simulator execution works end-to-end through parse_job
        let exec = bridge
            .request(&json!({
                "action": "execute",
                "backend": "abirqu_simulator",
                "simulator": "statevector",
                "shots": 64,
                "circuit": {
                    "num_qubits": 2,
                    "gates": [
                        {"name": "H", "qubits": [0]},
                        {"name": "CNOT", "qubits": [0, 1]}
                    ]
                }
            }))
            .expect("simulator execute request");
        assert_eq!(exec["status"], "ok");
        let job = parse_job(&exec["data"]);
        assert!(!job.job_id.is_empty());
        assert_eq!(job.execution_mode, "simulator");

        // 4. Tutorials listing finds repository/packaged tutorials
        let tuts = bridge
            .request(&json!({"action": "list_tutorials"}))
            .expect("list_tutorials request");
        assert_eq!(tuts["status"], "ok");
        let total = tuts["data"]["total"].as_u64().unwrap_or(0);
        assert!(Path::new("../../tutorials").is_dir() && total >= 200 || total == tuts["data"]["tutorials"].as_array().map(|a| a.len() as u64).unwrap_or(0));

        bridge.stop().expect("PythonBridge stop");
    }
}
