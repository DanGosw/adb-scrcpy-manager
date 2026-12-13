use serde::{Deserialize, Serialize};
use std::{collections::HashMap, fs, path::PathBuf, process::{Child, Command, Stdio}, sync::Mutex};
use tauri::{AppHandle, Manager, State};

struct AppState { processes: Mutex<HashMap<String, Child>> }

#[derive(Serialize, Deserialize, Clone, Default)]
#[serde(rename_all = "camelCase")]
struct SavedDevice { name: String, ip: String, port: u16 }

#[derive(Serialize, Clone)]
#[serde(rename_all = "camelCase")]
struct Device { serial: String, state: String, model: String, product: String, transport: String }

#[derive(Serialize, Clone)]
#[serde(rename_all = "camelCase")]
struct Discovered { ip: String, port: Option<u16>, pairing_port: Option<u16>, name: String, state: String, source: String }

fn binary(app: &AppHandle, name: &str) -> String {
    let exe = if cfg!(windows) { format!("{name}.exe") } else { name.to_string() };
    let candidates = [app.path().resource_dir().ok().map(|p| p.join("binaries").join(&exe)),
        std::env::current_exe().ok().and_then(|p| p.parent().map(|d| d.join("tools").join(&exe)))];
    candidates.into_iter().flatten().find(|p| p.is_file()).map(|p| p.to_string_lossy().to_string()).unwrap_or_else(|| exe)
}

fn command(app: &AppHandle, name: &str, args: &[&str]) -> Result<String, String> {
    let output = Command::new(binary(app, name)).args(args).output().map_err(|e| format!("No se pudo ejecutar {name}: {e}. Instálalo o configura su ruta en Ajustes."))?;
    let stdout = String::from_utf8_lossy(&output.stdout).trim().to_string();
    let stderr = String::from_utf8_lossy(&output.stderr).trim().to_string();
    let result = if stdout.is_empty() { stderr } else if stderr.is_empty() { stdout.clone() } else { format!("{stdout}\n{stderr}") };
    if !output.status.success() { return Err(if result.is_empty() { format!("{name} terminó con código {}", output.status) } else { result }); }
    Ok(result)
}

fn config_path(app: &AppHandle, name: &str) -> Result<PathBuf, String> {
    let dir = app.path().app_config_dir().map_err(|e| e.to_string())?;
    fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    Ok(dir.join(name))
}

fn read_saved(app: &AppHandle) -> Vec<SavedDevice> {
    config_path(app, "devices.json").ok().and_then(|p| fs::read_to_string(p).ok()).and_then(|s| serde_json::from_str(&s).ok()).unwrap_or_default()
}

fn write_saved(app: &AppHandle, devices: &[SavedDevice]) -> Result<(), String> {
    let path = config_path(app, "devices.json")?;
    let temp = path.with_extension("tmp");
    fs::write(&temp, serde_json::to_vec_pretty(devices).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
    fs::rename(temp, path).map_err(|e| e.to_string())
}

#[tauri::command]
async fn list_devices(app: AppHandle) -> Result<Vec<Device>, String> {
    let output = command(&app, "adb", &["devices", "-l"])?;
    Ok(output.lines().filter_map(|line| {
        let parts: Vec<&str> = line.split_whitespace().collect();
        if parts.len() < 2 || parts[0].starts_with('*') || parts[0] == "List" || parts[0] == "adb" { return None; }
        let prop = |key: &str| parts.iter().find_map(|p| p.strip_prefix(&format!("{key}:"))).unwrap_or("").replace('_', " ");
        let serial = parts[0].to_string();
        Some(Device { transport: if serial.contains(':') { "wireless" } else { "usb" }.into(), serial, state: parts[1].into(), model: prop("model"), product: prop("product") })
    }).collect())
}

#[tauri::command]
async fn get_saved_devices(app: AppHandle) -> Vec<SavedDevice> { read_saved(&app) }

#[tauri::command]
async fn save_device(app: AppHandle, name: String, ip: String, port: u16) -> Result<Vec<SavedDevice>, String> {
    if ip.trim().is_empty() || port == 0 { return Err("Introduce una IP y un puerto válido.".into()); }
    let mut devices = read_saved(&app);
    devices.retain(|d| !(d.ip == ip.trim() && d.port == port));
    devices.push(SavedDevice { name: if name.trim().is_empty() { ip.trim().into() } else { name.trim().into() }, ip: ip.trim().into(), port });
    write_saved(&app, &devices)?; Ok(devices)
}

#[tauri::command]
async fn remove_saved_device(app: AppHandle, ip: String, port: u16) -> Result<Vec<SavedDevice>, String> {
    let mut devices = read_saved(&app); devices.retain(|d| !(d.ip == ip && d.port == port)); write_saved(&app, &devices)?; Ok(devices)
}

#[tauri::command]
async fn connect_device(app: AppHandle, ip: String, port: u16) -> Result<String, String> { command(&app, "adb", &["connect", &format!("{}:{}", ip.trim(), port)]) }

#[tauri::command]
async fn disconnect_device(app: AppHandle, serial: String) -> Result<String, String> { command(&app, "adb", &["disconnect", serial.trim()]) }

#[tauri::command]
async fn pair_device(app: AppHandle, ip: String, port: u16, code: String) -> Result<String, String> { command(&app, "adb", &["pair", &format!("{}:{}", ip.trim(), port), code.trim()]) }

#[tauri::command]
async fn scan_network(app: AppHandle) -> Result<Vec<Discovered>, String> {
    let saved = read_saved(&app);
    let output = command(&app, "adb", &["mdns", "services"])?;
    let mut found: HashMap<String, Discovered> = HashMap::new();
    for line in output.lines() {
        let parts: Vec<&str> = line.split_whitespace().collect();
        if parts.len() < 3 { continue; }
        let service = parts.iter().find(|v| v.contains("_adb-tls-")).copied().unwrap_or("");
        let Some((host, port_text)) = parts.iter().rev().find_map(|p| p.rsplit_once(':')) else { continue; };
        let Ok(port) = port_text.parse::<u16>() else { continue; };
        if service.contains("pairing") {
            let item = found.entry(host.to_string()).or_insert(Discovered { ip: host.into(), port: None, pairing_port: None, name: parts[0].into(), state: "pairing".into(), source: "mDNS".into() }); item.pairing_port = Some(port);
        } else if service.contains("connect") {
            let item = found.entry(host.to_string()).or_insert(Discovered { ip: host.into(), port: None, pairing_port: None, name: parts[0].into(), state: "wireless".into(), source: "mDNS".into() }); item.port = Some(port); item.state = "wireless".into();
        }
    }
    for device in saved { found.entry(device.ip.clone()).or_insert(Discovered { ip: device.ip, port: Some(device.port), pairing_port: None, name: device.name, state: "saved".into(), source: "Guardado".into() }); }
    let mut devices: Vec<_> = found.into_values().collect(); devices.sort_by(|a,b| a.ip.cmp(&b.ip)); Ok(devices)
}

#[tauri::command]
async fn start_scrcpy(app: AppHandle, state: State<'_, AppState>, serial: String) -> Result<(), String> {
    let mut processes = state.processes.lock().map_err(|e| e.to_string())?;
    if processes.contains_key(&serial) { return Ok(()); }
    let child = Command::new(binary(&app, "scrcpy")).args(["--serial", &serial]).stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null()).spawn().map_err(|e| format!("No se pudo iniciar scrcpy: {e}"))?;
    processes.insert(serial, child); Ok(())
}

#[tauri::command]
async fn stop_scrcpy(state: State<'_, AppState>, serial: String) -> Result<(), String> {
    let mut processes = state.processes.lock().map_err(|e| e.to_string())?;
    if let Some(mut child) = processes.remove(&serial) { child.kill().map_err(|e| e.to_string())?; } Ok(())
}

#[tauri::command]
async fn get_diagnostics(app: AppHandle) -> Result<serde_json::Value, String> {
    let version = command(&app, "adb", &["version"])?;
    let devices = list_devices(app.clone()).await?;
    let services = command(&app, "adb", &["mdns", "services"]).unwrap_or_default();
    Ok(serde_json::json!({"version": version.lines().next().unwrap_or("ADB"), "devices": devices, "services": services, "scrcpy": binary(&app, "scrcpy")}))
}

pub fn run() {
    tauri::Builder::default().manage(AppState { processes: Mutex::new(HashMap::new()) })
        .invoke_handler(tauri::generate_handler![list_devices, get_saved_devices, save_device, remove_saved_device, connect_device, disconnect_device, pair_device, scan_network, start_scrcpy, stop_scrcpy, get_diagnostics])
        .run(tauri::generate_context!()).expect("error while running ADB Wireless Manager");
}
