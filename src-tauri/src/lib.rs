mod discovery;
use serde::{Deserialize, Serialize};
use std::{collections::HashMap, fs, path::PathBuf, process::{Child, Command, Stdio}, sync::Mutex};
use tauri::{AppHandle, Manager, State};
use tauri_plugin_dialog::DialogExt;

// Windows console tools otherwise flash a terminal each time ADB or scrcpy starts.
#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x08000000;

#[cfg(windows)]
fn hide_console_window(command: &mut Command) {
    use std::os::windows::process::CommandExt;
    command.creation_flags(CREATE_NO_WINDOW);
}

#[cfg(not(windows))]
fn hide_console_window(_command: &mut Command) {}

struct AppState {
    processes: Mutex<HashMap<String, Child>>,
    tool_preferences: Mutex<()>,
}

#[derive(Serialize, Deserialize, Clone, Default)]
#[serde(rename_all = "camelCase")]
struct SavedDevice { name: String, ip: String, port: u16 }

#[derive(Serialize, Clone)]
#[serde(rename_all = "camelCase")]
struct Device { serial: String, state: String, model: String, product: String, transport: String }

#[derive(Serialize, Clone)]
#[serde(rename_all = "camelCase")]
struct Discovered { ip: String, port: Option<u16>, pairing_port: Option<u16>, name: String, state: String, source: String }

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "lowercase")]
enum Tool {
    Adb,
    Scrcpy,
}

impl Tool {
    fn name(self) -> &'static str {
        match self {
            Self::Adb => "adb",
            Self::Scrcpy => "scrcpy",
        }
    }

    fn executable(self) -> String {
        if cfg!(windows) { format!("{}.exe", self.name()) } else { self.name().into() }
    }

    fn preference(self, app: &AppHandle) -> Result<PathBuf, String> {
        config_path(app, &format!("{}.json", self.name()))
    }
}

#[derive(Serialize)]
struct ToolPath {
    selected: Option<PathBuf>,
    resolved: PathBuf,
}

fn selected_path(app: &AppHandle, tool: Tool) -> Result<Option<PathBuf>, String> {
    match fs::read(tool.preference(app)?) {
        Ok(data) => serde_json::from_slice(&data).map_err(|e| e.to_string()),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(None),
        Err(e) => Err(e.to_string()),
    }
}

fn automatic_path(app: &AppHandle, tool: Tool) -> PathBuf {
    let exe = tool.executable();
    let candidates = [
        app.path().resource_dir().ok().map(|p| p.join("binaries").join(&exe)),
        std::env::current_exe().ok().and_then(|p| p.parent().map(|d| d.join("tools").join(&exe))),
    ];
    candidates.into_iter().flatten().find(|p| p.is_file()).unwrap_or_else(|| exe.into())
}

fn tool_path(app: &AppHandle, tool: Tool) -> Result<ToolPath, String> {
    let selected = selected_path(app, tool)?;
    let resolved = selected.clone().unwrap_or_else(|| automatic_path(app, tool));
    Ok(ToolPath { selected, resolved })
}

#[tauri::command]
fn get_tool_path(app: AppHandle, tool: Tool) -> Result<ToolPath, String> {
    tool_path(&app, tool)
}

#[tauri::command]
async fn choose_tool_path(
    app: AppHandle,
    window: tauri::WebviewWindow,
    tool: Tool,
) -> Result<Option<ToolPath>, String> {
    let exe = tool.executable();
    let mut dialog = app.dialog().file().set_parent(&window).set_title(format!("Seleccionar {exe}"));
    if cfg!(windows) {
        dialog = dialog.add_filter("Ejecutables", &["exe"]);
    }
    let Some(file) = dialog.blocking_pick_file() else { return Ok(None); };
    let path = file.into_path().map_err(|e| e.to_string())?;
    let valid_name = path.file_name().and_then(|name| name.to_str()).is_some_and(|name| {
        if cfg!(windows) { name.eq_ignore_ascii_case(&exe) } else { name == exe }
    });
    if !path.is_absolute() || !path.is_file() || !valid_name {
        return Err(format!("Selecciona el archivo ejecutable {exe}."));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        if fs::metadata(&path).map_err(|e| e.to_string())?.permissions().mode() & 0o111 == 0 {
            return Err(format!("{exe} no tiene permiso de ejecución."));
        }
    }
    let state = app.state::<AppState>();
    let _write_guard = state.tool_preferences.lock().map_err(|e| e.to_string())?;
    let preference = tool.preference(&app)?;
    let temp = preference.with_extension("tmp");
    fs::write(&temp, serde_json::to_vec(&path).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
    fs::rename(temp, preference).map_err(|e| e.to_string())?;
    Ok(Some(ToolPath { selected: Some(path.clone()), resolved: path }))
}

#[tauri::command]
fn reset_tool_path(app: AppHandle, tool: Tool) -> Result<ToolPath, String> {
    let state = app.state::<AppState>();
    let _write_guard = state.tool_preferences.lock().map_err(|e| e.to_string())?;
    match fs::remove_file(tool.preference(&app)?) {
        Ok(()) => {}
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
        Err(e) => return Err(e.to_string()),
    }
    Ok(ToolPath { selected: None, resolved: automatic_path(&app, tool) })
}

fn command(app: &AppHandle, tool: Tool, args: &[&str]) -> Result<String, String> {
    let name = tool.name();
    let mut process = Command::new(tool_path(app, tool)?.resolved);
    hide_console_window(&mut process);
    let output = process.args(args).output().map_err(|e| format!("No se pudo ejecutar {name}: {e}. Instálalo o configura su ruta en Ajustes."))?;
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
    let output = command(&app, Tool::Adb, &["devices", "-l"])?;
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
async fn connect_device(app: AppHandle, ip: String, port: u16) -> Result<String, String> {
    let output = command(&app, Tool::Adb, &["connect", &format!("{}:{}", ip.trim(), port)])?;
    check_adb_result(output, false)
}

#[tauri::command]
async fn disconnect_device(app: AppHandle, serial: String) -> Result<String, String> { command(&app, Tool::Adb, &["disconnect", serial.trim()]) }

#[tauri::command]
async fn pair_device(app: AppHandle, ip: String, port: u16, code: String) -> Result<String, String> {
    if code.len() != 6 || !code.bytes().all(|b| b.is_ascii_digit()) {
        return Err("El código debe tener seis dígitos.".into());
    }
    let output = command(&app, Tool::Adb, &["pair", &format!("{}:{}", ip.trim(), port), &code])?;
    check_adb_result(output, true)
}

#[tauri::command]
async fn scan_network(app: AppHandle, adapter_ip: Option<std::net::Ipv4Addr>) -> Result<Vec<Discovered>, String> {
    if let Some(ip) = adapter_ip {
        let adapter = discovery::list_adapters().await?.into_iter().find(|a| a.ip == ip)
            .ok_or("La interfaz cambió. Actualiza las redes y vuelve a intentarlo.")?;
        return tauri::async_runtime::spawn_blocking(move || discovery::browse(adapter))
            .await.map_err(|e| e.to_string())?;
    }
    let mut found = HashMap::new();
    for attempt in 0..3 {
        let output = command(&app, Tool::Adb, &["mdns", "services"])?;
        for line in output.lines() {
            let mut parts = line.split_whitespace();
            let Some(name) = parts.next() else { continue };
            let Some(service) = parts.find(|v| v.starts_with("_adb")) else { continue };
            for endpoint in parts {
                if let Ok(addr) = endpoint.parse::<std::net::SocketAddrV4>() {
                    discovery::record(&mut found, service, name, *addr.ip(), addr.port());
                }
            }
        }
        if !found.is_empty() || attempt == 2 { break; }
        tauri::async_runtime::spawn_blocking(|| std::thread::sleep(std::time::Duration::from_secs(1)))
            .await.map_err(|e| e.to_string())?;
    }
    let mut devices: Vec<_> = found.into_values().collect(); devices.sort_by(|a,b| a.ip.cmp(&b.ip)); Ok(devices)
}

#[tauri::command]
async fn start_scrcpy(app: AppHandle, state: State<'_, AppState>, serial: String) -> Result<(), String> {
    let mut processes = state.processes.lock().map_err(|e| e.to_string())?;
    if let Some(child) = processes.get_mut(&serial) {
        if child.try_wait().map_err(|e| e.to_string())?.is_none() { return Ok(()); }
        processes.remove(&serial);
    }
    let adb = tool_path(&app, Tool::Adb)?;
    let scrcpy = tool_path(&app, Tool::Scrcpy)?;
    let mut command = Command::new(scrcpy.resolved);
    hide_console_window(&mut command);
    if adb.resolved.is_absolute() {
        command.env("ADB", adb.resolved);
    }
    let child = command.args(["--serial", &serial]).stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null()).spawn().map_err(|e| format!("No se pudo iniciar scrcpy: {e}. Revisa su ruta en Ajustes."))?;
    processes.insert(serial, child); Ok(())
}

#[tauri::command]
async fn stop_scrcpy(state: State<'_, AppState>, serial: String) -> Result<(), String> {
    let mut processes = state.processes.lock().map_err(|e| e.to_string())?;
    if let Some(mut child) = processes.remove(&serial) { child.kill().map_err(|e| e.to_string())?; } Ok(())
}

#[tauri::command]
async fn get_diagnostics(app: AppHandle) -> Result<serde_json::Value, String> {
    let version = command(&app, Tool::Adb, &["version"])?;
    let devices = list_devices(app.clone()).await?;
    let services = command(&app, Tool::Adb, &["mdns", "services"]).unwrap_or_default();
    Ok(serde_json::json!({"version": version.lines().next().unwrap_or("ADB"), "devices": devices, "services": services, "adb": tool_path(&app, Tool::Adb)?.resolved, "scrcpy": tool_path(&app, Tool::Scrcpy)?.resolved}))
}

pub fn run() {
    tauri::Builder::default().plugin(tauri_plugin_dialog::init()).manage(AppState { processes: Mutex::new(HashMap::new()), tool_preferences: Mutex::new(()) })
        .invoke_handler(tauri::generate_handler![get_tool_path, choose_tool_path, reset_tool_path, list_devices, get_saved_devices, save_device, remove_saved_device, connect_device, disconnect_device, pair_device, discovery::list_adapters, scan_network, start_scrcpy, stop_scrcpy, get_diagnostics])
        .run(tauri::generate_context!()).expect("error while running ADB Wireless Manager");
}

// Some versions of adb report authentication failures with exit status zero.
fn check_adb_result(output: String, pairing: bool) -> Result<String, String> {
    let success = output.lines().any(|line| {
        let line = line.trim().to_ascii_lowercase();
        if pairing {
            line.starts_with("successfully paired to ")
        } else {
            line.starts_with("connected to ") || line.starts_with("already connected to ")
        }
    });
    if success {
        Ok(output)
    } else if output.trim().is_empty() {
        Err("ADB no confirmó la operación.".into())
    } else {
        Err(output)
    }
}

#[cfg(test)]
mod connection_tests {
    use super::check_adb_result;

    #[test]
    fn distinguishes_pairing_from_connection() {
        let paired = "Successfully paired to 192.168.1.2:12345 [guid=test]";
        assert!(check_adb_result(paired.into(), true).is_ok());
        assert!(check_adb_result(paired.into(), false).is_err());
        assert!(check_adb_result("Failed: wrong code".into(), true).is_err());
    }

    #[test]
    fn rejects_unsuccessful_connections() {
        assert!(check_adb_result("failed to authenticate to 192.168.1.2:5555".into(), false).is_err());
        assert!(check_adb_result("already connected to 192.168.1.2:5555".into(), false).is_ok());
        assert!(check_adb_result("connected to 192.168.1.2:5555".into(), false).is_ok());
    }
}
