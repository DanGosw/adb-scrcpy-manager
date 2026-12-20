use super::Discovered;
use serde::Serialize;
use socket2::{Domain, Socket, Type};
use std::{
    collections::HashMap,
    net::{Ipv4Addr, SocketAddrV4, UdpSocket},
    process::Command,
    time::{Duration, Instant},
};

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x08000000;

#[derive(Serialize)]
pub struct Adapter {
    name: String,
    pub ip: Ipv4Addr,
    prefix: u8,
}

#[tauri::command]
pub async fn list_adapters() -> Result<Vec<Adapter>, String> {
    #[cfg(windows)]
    let mut command = Command::new("powershell.exe");
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(CREATE_NO_WINDOW);
    }
    let output = command.args(["-NoProfile", "-NonInteractive", "-Command", r#"
        [Console]::OutputEncoding = [Text.Encoding]::UTF8
        $ErrorActionPreference = 'Stop'
        Get-NetAdapter | Where-Object Status -eq Up | ForEach-Object {
            $kind = switch ([int]$_.ifType) { 71 {'Wi-Fi'} 6 {'Ethernet'} default {'Red'} }
            Get-NetIPAddress -InterfaceIndex $_.ifIndex -AddressFamily IPv4 -AddressState Preferred -ErrorAction SilentlyContinue |
                ForEach-Object { "$($_.IPAddress)/$($_.PrefixLength) $kind · $($_.InterfaceAlias)" }
        }
    "#]).output();
    #[cfg(not(windows))]
    let output = Command::new("ip")
        .args(["-o", "-4", "addr", "show", "up", "scope", "global"])
        .output();
    let output = output.map_err(|e| format!("No se pudieron consultar los adaptadores: {e}"))?;
    if !output.status.success() {
        return Err(format!(
            "Error al consultar las interfaces: {}",
            String::from_utf8_lossy(&output.stderr)
        ));
    }
    Ok(String::from_utf8_lossy(&output.stdout)
        .lines()
        .filter_map(|line| {
            #[cfg(windows)]
            let (cidr, name) = line.split_once(' ')?;
            #[cfg(not(windows))]
            let (cidr, name) = {
                let mut fields = line.split_whitespace();
                let id = fields.nth(1)?.split('@').next()?;
                let kind = if id.starts_with("wl")
                    || std::path::Path::new("/sys/class/net")
                        .join(id)
                        .join("wireless")
                        .exists()
                {
                    "Wi-Fi"
                } else if id.starts_with("en") || id.starts_with("eth") {
                    "Ethernet"
                } else {
                    "Red"
                };
                (fields.nth(1)?, format!("{kind} · {id}"))
            };
            let (ip, prefix) = cidr.split_once('/')?;
            let ip: Ipv4Addr = ip.parse().ok()?;
            let prefix = prefix.parse().ok()?;
            (prefix <= 32 && !ip.is_link_local() && !ip.is_loopback()).then(|| Adapter {
                name: name.into(),
                ip,
                prefix,
            })
        })
        .collect())
}

type Results = HashMap<String, Discovered>;

pub fn record(found: &mut Results, service: &str, name: &str, ip: Ipv4Addr, port: u16) {
    let pairing = service.starts_with("_adb-tls-pairing._tcp");
    if port == 0
        || !(pairing
            || service.starts_with("_adb-tls-connect._tcp")
            || service.starts_with("_adb._tcp"))
    {
        return;
    }
    let item = found.entry(ip.to_string()).or_insert_with(|| Discovered {
        ip: ip.to_string(),
        port: None,
        pairing_port: None,
        name: name.into(),
        state: "pairing".into(),
        source: "mDNS".into(),
    });
    if pairing {
        item.pairing_port = Some(port);
    } else {
        if item.port.is_none() || service.starts_with("_adb-tls-connect.") {
            item.port = Some(port);
        }
        item.state = "wireless".into();
    }
}

fn number(data: &[u8], pos: usize) -> Option<u16> {
    Some(u16::from_be_bytes(data.get(pos..pos + 2)?.try_into().ok()?))
}

// Compression pointers change the read position, but consume only two bytes.
fn dns_name(data: &[u8], cursor: &mut usize) -> Option<String> {
    let mut pos = *cursor;
    let mut jumped = false;
    let mut labels = Vec::new();
    for _ in 0..128 {
        let size = *data.get(pos)? as usize;
        if size & 192 == 192 {
            if !jumped {
                *cursor = pos + 2;
            }
            jumped = true;
            pos = (number(data, pos)? & 0x3fff) as usize;
            continue;
        }
        pos += 1;
        if size == 0 {
            if !jumped {
                *cursor = pos;
            }
            return Some(labels.join("."));
        }
        if size > 63 {
            return None;
        }
        labels.push(std::str::from_utf8(data.get(pos..pos + size)?).ok()?);
        pos += size;
    }
    None
}

#[derive(Default)]
struct Answers {
    addresses: HashMap<String, Ipv4Addr>,
    services: HashMap<String, (String, u16)>,
}

impl Answers {
    fn read(&mut self, data: &[u8]) -> Option<()> {
        if data.get(2)? & 128 == 0 {
            return None;
        }
        let mut pos = 12;
        for _ in 0..number(data, 4)? {
            dns_name(data, &mut pos)?;
            pos += 4;
        }
        while pos < data.len() {
            let owner = dns_name(data, &mut pos)?;
            let kind = number(data, pos)?;
            let len = number(data, pos + 8)? as usize;
            pos += 10;
            let bytes = data.get(pos..pos + len)?;
            match kind {
                1 if len == 4 => {
                    self.addresses.insert(
                        owner.to_ascii_lowercase(),
                        Ipv4Addr::new(bytes[0], bytes[1], bytes[2], bytes[3]),
                    );
                }
                33 if len >= 7 => {
                    let mut target = pos + 6;
                    let host = dns_name(data, &mut target)?.to_ascii_lowercase();
                    if target == pos + len {
                        self.services.insert(owner, (host, number(bytes, 4)?));
                    }
                }
                _ => {}
            }
            pos += len;
        }
        Some(())
    }
}

// A query from an ephemeral port requests unicast replies to this adapter.
pub fn browse(adapter: Adapter) -> Result<Vec<Discovered>, String> {
    let socket = Socket::new(Domain::IPV4, Type::DGRAM, None).map_err(|e| e.to_string())?;
    socket
        .bind(&SocketAddrV4::new(adapter.ip, 0).into())
        .map_err(|e| e.to_string())?;
    socket
        .set_multicast_if_v4(&adapter.ip)
        .map_err(|e| e.to_string())?;
    socket
        .set_multicast_ttl_v4(255)
        .map_err(|e| e.to_string())?;
    let socket: UdpSocket = socket.into();
    let mut answers = Answers::default();
    for _ in 0..2 {
        for service in ["_adb-tls-connect", "_adb-tls-pairing", "_adb"] {
            let mut query = vec![0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0];
            for label in [service, "_tcp", "local"] {
                query.push(label.len() as u8);
                query.extend(label.as_bytes());
            }
            query.extend([0, 0, 12, 0, 1]);
            socket
                .send_to(&query, (Ipv4Addr::new(224, 0, 0, 251), 5353))
                .map_err(|e| e.to_string())?;
        }
        let end = Instant::now() + Duration::from_millis(1200);
        let mut buf = [0; 9000];
        while Instant::now() < end {
            socket
                .set_read_timeout(Some(
                    end.saturating_duration_since(Instant::now())
                        .max(Duration::from_millis(1)),
                ))
                .map_err(|e| e.to_string())?;
            match socket.recv_from(&mut buf) {
                Ok((size, addr)) if addr.port() == 5353 => {
                    answers.read(&buf[..size]);
                }
                Ok(_) => {}
                Err(e)
                    if matches!(
                        e.kind(),
                        std::io::ErrorKind::WouldBlock | std::io::ErrorKind::TimedOut
                    ) =>
                {
                    break
                }
                Err(e) => return Err(e.to_string()),
            }
        }
    }
    let mut found = Results::new();
    for (owner, (target, port)) in answers.services {
        let Some(&ip) = answers.addresses.get(&target) else {
            continue;
        };
        if (u32::from(ip) ^ u32::from(adapter.ip)).leading_zeros() < adapter.prefix as u32 {
            continue;
        }
        if let Some((name, service)) = owner.split_once('.') {
            record(&mut found, &service.to_ascii_lowercase(), name, ip, port);
        }
    }
    Ok(found.into_values().collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_compressed_adb_response() {
        let mut packet = vec![0, 0, 132, 0, 0, 0, 0, 2, 0, 0, 0, 0];
        packet.extend(b"\x05phone\x10_adb-tls-connect\x04_tcp\x05local\0");
        packet.extend([0, 33, 0, 1, 0, 0, 0, 60, 0, 14, 0, 0, 0, 0, 0x12, 0x34]);
        let host = packet.len() as u8;
        packet.extend(b"\x05phone\xc0\x28");
        packet.extend([192, host, 0, 1, 0, 1, 0, 0, 0, 60, 0, 4, 192, 168, 1, 42]);
        let mut answers = Answers::default();
        answers.read(&packet).unwrap();
        let (target, port) = &answers.services["phone._adb-tls-connect._tcp.local"];
        assert_eq!(*port, 0x1234);
        assert_eq!(answers.addresses[target], Ipv4Addr::new(192, 168, 1, 42));
        for len in 0..packet.len() {
            Answers::default().read(&packet[..len]);
        }
        assert!(dns_name(&[192, 0], &mut 0).is_none());
    }

    #[test]
    fn merges_pair_and_connect_ports() {
        let mut found = Results::new();
        let ip = Ipv4Addr::new(192, 168, 1, 42);
        record(&mut found, "_adb-tls-connect._tcp.", "phone", ip, 32000);
        record(&mut found, "_adb-tls-pairing._tcp.", "phone", ip, 32100);
        record(&mut found, "_adb._tcp.", "phone", ip, 5555);
        let item = &found[&ip.to_string()];
        assert_eq!((item.port, item.pairing_port), (Some(32000), Some(32100)));
    }
}
