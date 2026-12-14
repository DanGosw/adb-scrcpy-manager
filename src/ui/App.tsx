import { useCallback, useEffect, useMemo, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { Activity, ArrowDownToLine, ArrowRight, Bookmark, Check, Gauge, House, Laptop, LoaderCircle, Menu, Monitor, Moon, Network, Plus, Radio, RefreshCw, Search, Settings2, ShieldCheck, Smartphone, Sun, Terminal, Wifi, X } from "lucide-react";

type Device = { serial:string; state:string; model:string; product:string; transport:string };
type Saved = { name:string; ip:string; port:number };
type Adapter = { name:string; ip:string; prefix:number };
type Found = { ip:string; port:number|null; pairingPort:number|null; name:string; state:string; source:string };
type Page = "overview"|"devices"|"discovery"|"activity"|"settings";
const themes = [
  { id: "dark", label: "Grafito", dark: true },
  { id: "midnight", label: "Medianoche", dark: true },
  { id: "plum", label: "Ciruela", dark: true },
  { id: "light", label: "Niebla", dark: false },
  { id: "sand", label: "Arena", dark: false },
  { id: "lavender", label: "Lavanda", dark: false },
] as const;

type Theme = typeof themes[number]["id"];
type Tool = "adb" | "scrcpy";
type ToolPath = { selected: string | null; resolved: string };
const tools = [{ id: "adb", label: "ADB", icon: Terminal }, { id: "scrcpy", label: "scrcpy", icon: Monitor }] as const;

type Toast = { id:number; text:string; kind:"success"|"error"|"info" };
const isDesktop = typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
const call = <T,>(command:string,args?:Record<string,unknown>) => isDesktop ? invoke<T>(command,args) : Promise.reject(new Error("Abre la aplicación de escritorio para usar ADB."));
const nav: {id:Page; label:string; icon:typeof House}[] = [{id:"overview",label:"Inicio",icon:House},{id:"devices",label:"Dispositivos",icon:Smartphone},{id:"discovery",label:"Descubrir",icon:Wifi},{id:"activity",label:"Actividad",icon:Activity}];

export default function App(){
  const [page,setPage]=useState<Page>("overview"),[devices,setDevices]=useState<Device[]>([]),[saved,setSaved]=useState<Saved[]>([]),[found,setFound]=useState<Found[]>([]),[busy,setBusy]=useState<Record<string,boolean>>({}),[scanProgress,setScanProgress]=useState(0),[query,setQuery]=useState(""),[menu,setMenu]=useState(false),[toasts,setToasts]=useState<Toast[]>([]),[events,setEvents]=useState<{time:string;text:string;kind:string}[]>([]),[diagnostic,setDiagnostic]=useState<string>("");
  const [dialog,setDialog] = useState<ConnectionDraft|null>(null);
  const openPair = (device?:Found) => setDialog({pair:true,ip:device?.ip,port:device?.port,pairingPort:device?.pairingPort});
  const pairButton = <button className="button secondary" onClick={()=>openPair()}><ShieldCheck size={16}/> Vincular con código</button>;

  const [theme, setTheme] = useState<Theme>(() => themes.find(item => item.id === localStorage.getItem("theme"))?.id ?? "dark");
  const [toolPaths, setToolPaths] = useState<Partial<Record<Tool, ToolPath>>>({});
  const [toolError, setToolError] = useState("");
  const [changingTool, setChangingTool] = useState(false);

  const toast=(text:string,kind:Toast["kind"]="info")=>{const id=Date.now()+Math.random();setToasts(v=>[...v,{id,text,kind}]);window.setTimeout(()=>setToasts(v=>v.filter(x=>x.id!==id)),4000);setEvents(v=>[{time:new Date().toLocaleTimeString(),text,kind},...v].slice(0,150));};
  const run=async<T,>(key:string,fn:()=>Promise<T>,ok?:(value:T)=>void)=>{setBusy(v=>({...v,[key]:true}));try{const value=await fn();ok?.(value);return value;}catch(e){toast(String(e),"error");return undefined;}finally{setBusy(v=>({...v,[key]:false}));}};
  const refresh=useCallback(async()=>{if(!isDesktop)return;setBusy(v=>({...v,refresh:true}));try{const value=await call<Device[]>("list_devices");setDevices(value);setEvents(v=>[{time:new Date().toLocaleTimeString(),text:"Dispositivos actualizados",kind:"success"},...v].slice(0,150));}catch(e){toast(String(e),"error");}finally{setBusy(v=>({...v,refresh:false}));}},[]);
  useEffect(()=>{localStorage.setItem("theme",theme)},[theme]);
  useEffect(()=>{if(!isDesktop){toast("Vista previa: abre Tauri para conectar con ADB.","info");return;}void refresh();void call<Saved[]>("get_saved_devices").then(setSaved).catch(e=>toast(String(e),"error"));const id=window.setInterval(()=>{void refresh();},10000);return()=>window.clearInterval(id);},[refresh]);
  useEffect(() => {
    if (!isDesktop) return;
    for (const { id } of tools) {
      void call<ToolPath>("get_tool_path", { tool: id }).then(value => {
        setToolPaths(paths => ({ ...paths, [id]: value }));
      }).catch(error => setToolError(String(error)));
    }
  }, []);

  async function changeToolPath(tool: Tool, reset: boolean) {
    setChangingTool(true);
    setToolError("");
    try {
      const value = await call<ToolPath | null>(reset ? "reset_tool_path" : "choose_tool_path", { tool });
      if (!value) return;
      setToolPaths(paths => ({ ...paths, [tool]: value }));
      setDiagnostic("");
      toast(reset ? `Detección automática restaurada para ${tool}` : `Ruta de ${tool} guardada`, "success");
      if (tool === "adb") void refresh();
    } catch (error) {
      setToolError(String(error));
    } finally {
      setChangingTool(false);
    }
  }

  const connected=devices.filter(d=>d.state==="device"),filtered=devices.filter(d=>`${d.serial} ${d.model} ${d.product}`.toLowerCase().includes(query.toLowerCase()));
  const action=async(key:string,cmd:string,args:Record<string,unknown>,success:string)=>{const result = await run(key,()=>call(cmd,args),()=>{toast(success,"success");void refresh();});
    if (cmd==="connect_device" && result===undefined) {
      setDialog({pair:false,ip:String(args.ip),port:Number(args.port),failed:true});
    }};
  const [adapters,setAdapters] = useState<Adapter[]>([]);
  const [adapterIp,setAdapterIp] = useState("");
  const loadAdapters = () => run("networks", () => call<Adapter[]>("list_adapters"), items => {
    setAdapters(items);
    setAdapterIp(current => items.some(item => item.ip === current) ? current : "");
    setFound([]);
  });
  useEffect(() => {
    if (page === "discovery" && isDesktop) void loadAdapters();
  }, [page]);
  const discover=async()=>{
    if (!isDesktop || busy.scan || busy.networks) return;
    setFound([]);
    setScanProgress(12);
    const timer=window.setInterval(()=>setScanProgress(v=>Math.min(92,v+Math.random()*11)),400);
    await run("scan",()=>call<Found[]>("scan_network",{adapterIp:adapterIp || null}),v=>{
      setFound(v);
      setScanProgress(100);
      toast(v.length ? `${v.length} equipos encontrados` : "Sin anuncios ADB. Comprueba la depuración inalámbrica y la red seleccionada.",v.length ? "success" : "info");
    });
    window.clearInterval(timer);
  };

  const filteredFound=useMemo(()=>found.filter(d=>`${d.ip} ${d.name} ${d.state}`.toLowerCase().includes(query.toLowerCase())),[found,query]);
  const go=(target:Page)=>{setPage(target);setMenu(false);setQuery("");};
  const title={overview:"Inicio",devices:"Dispositivos",discovery:"Descubrir",activity:"Actividad",settings:"Ajustes"}[page];
  return <div className="app" data-theme={theme}>
    <aside className={`sidebar ${menu?"open":""}`}><div className="brand"><div className="brand-mark"><Radio size={19}/></div><div><strong>signal<span>/</span>link</strong><small>ADB WIRELESS MANAGER</small></div><button className="icon-button mobile-close" onClick={()=>setMenu(false)} aria-label="Cerrar menú"><X/></button></div>
      <div className="nav-label">Espacio</div><nav>{nav.map(item=><button key={item.id} className={`nav-item ${page===item.id?"active":""}`} onClick={()=>go(item.id)}><item.icon size={18}/><span>{item.label}</span>{item.id==="devices"&&connected.length>0&&<em>{connected.length}</em>}</button>)}</nav>
      <div className="nav-label second-label">Preferencias</div><button className={`nav-item ${page==="settings"?"active":""}`} onClick={()=>go("settings")}><Settings2 size={18}/><span>Ajustes</span></button>
      <div className="sidebar-spacer"/>
      <div className="sidebar-status"><Smartphone size={17}/><div><strong>{isDesktop ? `${connected.length} dispositivos conectados` : "Vista previa"}</strong></div></div>
    </aside>
    {menu&&<button className="scrim" aria-label="Cerrar menú" onClick={()=>setMenu(false)}/>}
    <main className="main">
      <header className="topbar">
        <div className="crumb"><button className="icon-button menu-trigger" onClick={() => setMenu(true)} aria-label="Abrir menú"><Menu/></button><strong>{title}</strong></div>
        <label className="theme-picker"><span>Tema</span><select value={theme} onChange={event => setTheme(event.target.value as Theme)}>
          {themes.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
        </select></label>
      </header>
      <section className="viewport" key={page}><div className="page-content"><div className="page-heading"><div><h1>{page==="overview"?<>Tus dispositivos,<br className="mobile-break"/> <span>sin cables.</span></>:title}</h1><p>{page==="overview"?"Conecta, descubre y gestiona tus equipos Android desde un solo lugar.":page==="devices"?"Gestiona las conexiones activas y tus equipos guardados.":page==="discovery"?"Busca dispositivos disponibles en tu red local.":page==="activity"?"Un registro claro de lo que ocurre en tu sesión.":"Configura las herramientas y la apariencia."}</p></div>{page!=="settings"&&<button className="button primary" onClick={page==="discovery"?discover:refresh} disabled={!isDesktop || busy.scan || busy.networks || busy.refresh}>{busy.scan||busy.refresh?<LoaderCircle className="spin" size={16}/>:page==="discovery"?<Search size={16}/>:<RefreshCw size={16}/>} {busy.scan?"Buscando…":busy.refresh?"Actualizando…":page==="discovery"?"Iniciar búsqueda":"Actualizar"}</button>}</div>
      {page==="overview"&&<><div className="hero-panel"><div className="hero-copy"><h2>Depuración inalámbrica</h2><p>Busca dispositivos Android con la depuración inalámbrica activada.</p><div className="hero-actions"><button className="button hero-button" onClick={()=>go("discovery")}><Wifi size={16}/> Buscar dispositivos <ArrowRight size={15}/></button><button className="text-button" onClick={()=>openPair()}>Vincular con código <ArrowRight size={14}/></button></div></div><div className="orbit" aria-hidden="true"><div className="orbit-ring ring-one"/><div className="orbit-ring ring-two"/><div className="orbit-ring ring-three"/><div className="orbit-core"><Smartphone size={33}/></div><div className="orbit-node node-a"><Wifi size={15}/></div><div className="orbit-node node-b"><Radio size={15}/></div><div className="orbit-node node-c"><Check size={14}/></div></div></div>
      <div className="metric-row"><div className="metric"><span>Dispositivos conectados</span><div><strong>{connected.length.toString().padStart(2,"0")}</strong><span className="metric-icon accent"><Smartphone size={18}/></span></div><small><i className="live-dot"/> EN ESTA SESIÓN</small></div><div className="metric"><span>Dispositivos guardados</span><div><strong>{saved.length.toString().padStart(2,"0")}</strong><span className="metric-icon"><Laptop size={18}/></span></div><small>ACCESO RÁPIDO</small></div><div className="metric"><span>Modo de conexión</span><div><strong className="metric-word">Wireless</strong><span className="metric-icon"><Network size={18}/></span></div><small>ADB OVER TCP/IP</small></div></div>
      <div className="section-head"><div><span className="eyebrow">ENLACES ACTIVOS</span><h2>Dispositivos</h2></div><button className="text-button" onClick={()=>go("devices")}>Ver todo <ArrowRight size={14}/></button></div><DeviceList devices={connected.slice(0,3)} busy={busy} action={action} empty="Aún no hay dispositivos conectados." emptyAction={()=>go("discovery")} />
      <div className="bottom-grid"><button className="quick-card" onClick={()=>go("discovery")}><span className="quick-icon"><Search size={18}/></span><span><strong>Buscar en la red</strong><small>Descubre Android en tu Wi-Fi</small></span><ArrowRight size={16}/></button><button className="quick-card" onClick={()=>{go("devices");setDialog({pair:false})}}><span className="quick-icon violet"><Terminal size={18}/></span><span><strong>Conexión manual</strong><small>Añade una dirección IP</small></span><ArrowRight size={16}/></button></div></>}
      {page==="devices"&&<><div className="toolbar"><div className="search-field"><Search size={16}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Buscar por nombre, modelo o IP"/></div>{pairButton}<button className="button secondary" onClick={()=>setDialog({pair:false})}><Plus size={16}/> Conexión manual</button></div><div className="section-head"><div><span className="eyebrow">CONEXIONES ACTUALES</span><h2>En línea <span className="count-chip">{filtered.length}</span></h2></div><button className="text-button" onClick={refresh} disabled={!isDesktop || busy.refresh}>Actualizar lista <RefreshCw size={14} className={busy.refresh?"spin":""}/></button></div><DeviceList devices={filtered} busy={busy} action={action} empty="No hay conexiones que mostrar." emptyAction={()=>go("discovery")}/><div className="section-head saved-heading"><div><span className="eyebrow">TUS FAVORITOS</span><h2>Guardados <span className="count-chip">{saved.length}</span></h2></div></div>{saved.length===0?<Empty title="Todavía no guardas equipos" text="Conecta un dispositivo y podrás tenerlo a mano la próxima vez."/>:<div className="saved-list">{saved.map(d=><div className="saved-row" key={`${d.ip}:${d.port}`}><div className="device-glyph"><Smartphone size={19}/></div><div className="device-name"><strong>{d.name}</strong><span>{d.ip}:{d.port}</span></div><button className="button small secondary" onClick={()=>action("connect","connect_device",{ip:d.ip,port:d.port},`Conectado a ${d.name}`)} disabled={busy.connect}>{busy.connect?<LoaderCircle className="spin" size={15}/>:<Wifi size={15}/>} Conectar</button><button className="icon-button" onClick={()=>void run("remove",()=>call<Saved[]>("remove_saved_device",{ip:d.ip,port:d.port}),setSaved)} aria-label="Quitar guardado"><X size={16}/></button></div>)}</div>}</>}
      {page==="discovery" && <>
        <div className="scan-card">
          <div className="scan-graphic"><div className={`scan-wave ${busy.scan ? "scanning" : ""}`}/><div className="scan-wave wave-two"/><div className="scan-center"><Wifi size={27}/></div></div>
          <div className="scan-info"><div className="scan-title"><div><h2>Explora tu red local</h2><p>Buscaremos servicios de depuración inalámbrica que anuncian tus dispositivos.</p></div><span className={`scan-state ${busy.scan ? "working" : ""}`}><i className="live-dot"/>{busy.scan ? "Escaneando" : "Listo para buscar"}</span></div>
          <div className="adapter-picker">
            <label htmlFor="adapter">Red de búsqueda</label>
            <select id="adapter" value={adapterIp} disabled={busy.scan || busy.networks} onChange={e=>{setAdapterIp(e.target.value);setFound([]);}}>
              <option value="">{busy.networks ? "Consultando redes…" : "Automática · Todas las redes (ADB)"}</option>
              {adapters.map(a=><option key={a.name+a.ip} value={a.ip}>{a.name} · {a.ip}/{a.prefix}</option>)}
            </select>
            <button className="icon-button" aria-label="Actualizar redes" title="Actualizar redes" disabled={!isDesktop || busy.scan || busy.networks} onClick={()=>void loadAdapters()}><RefreshCw size={16} className={busy.networks ? "spin" : ""}/></button>
          </div>
          {busy.scan && <div className="progress-track"><span style={{width: `${scanProgress}%`}}/></div>}
          <div className="scan-footer"><span><ShieldCheck size={14}/> Solo se detectan equipos en tu red</span><span><Gauge size={14}/> Búsqueda rápida</span></div></div>
        </div>
        <div className="toolbar discovery-toolbar"><div className="search-field"><Search size={16}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Filtrar resultados"/></div>{pairButton}<span className="results-count">{filteredFound.length} RESULTADOS</span></div>
        {filteredFound.length > 0 ? <div className="discovery-list">{filteredFound.map(d => <div className="discovery-row" key={d.ip}><div className={`device-glyph ${d.state === "wireless" ? "connected-glyph" : ""}`}><Smartphone size={19}/></div><div className="device-name"><strong>{d.name || "Dispositivo Android"}</strong><span>{d.ip} <i/> {d.source}</span></div><span className={`device-state ${d.state}`}>{d.state === "wireless" ? "ADB detectado" : d.state === "pairing" ? "Requiere conexión" : "Guardado"}</span>{<button className="button small secondary" onClick={()=>openPair(d)}>Vincular</button>}{d.port && <><button className="button small secondary" onClick={()=>void run("save",()=>call<Saved[]>("save_device",{name:d.name||d.ip,ip:d.ip,port:d.port}),setSaved)}><Bookmark size={14}/> Guardar</button><button className="button small primary" onClick={()=>action("connect","connect_device",{ip:d.ip,port:d.port},`Conectado a ${d.ip}`)} disabled={busy.connect}>{busy.connect ? <LoaderCircle className="spin" size={14}/> : <Wifi size={14}/>} Conectar</button></>}</div>)}</div> : <Empty title={busy.scan ? "Buscando equipos…" : "Todavía no hay resultados"} text={busy.scan ? "Estamos consultando los servicios inalámbricos de ADB." : "Inicia una búsqueda o añade una dirección manualmente."} action={busy.scan ? undefined : discover} actionLabel="Buscar ahora"/>}
      </>}
      {page==="activity"&&<><div className="activity-bar"><div><span className="live-dot"/> SESIÓN ACTUAL</div><button className="text-button" onClick={()=>setEvents([])}>Limpiar registro <X size={14}/></button></div>{events.length?<div className="event-list">{events.map((e,i)=><div className="event-row" key={`${e.time}${i}`}><span className="event-dot"/><time>{e.time}</time><span className={`event-message ${e.kind}`}>{e.text}</span><span className="event-source">APP LOCAL</span></div>)}</div>:<Empty title="Todo en silencio" text="Las conexiones, búsquedas y acciones aparecerán aquí."/>}</>}
      {page === "settings" && <div className="settings-content">
        <section className="setting-section">
          <h2>Herramientas</h2>
          <p>Selecciona el ejecutable de cada herramienta. La detección automática busca junto a la aplicación y en el PATH del sistema.</p>
          {!isDesktop && <p>Abre la aplicación de escritorio para cambiar las rutas.</p>}
          <div className="tool-status">
            {tools.map(({ id, label, icon: Icon }) => {
              const path = toolPaths[id];
              return <div className="tool-row" key={id}>
                <span className="tool-icon"><Icon size={17}/></span>
                <div className="tool-copy">
                  <strong>{label}</strong>
                  <small>{path ? path.selected ? "Ruta personalizada" : "Detección automática" : isDesktop ? "Ruta sin confirmar" : "Disponible en escritorio"}</small>
                  {path && <code className="tool-path">{path.resolved}</code>}
                </div>
                <div className="tool-actions">
                  <button className="button secondary" disabled={!isDesktop || changingTool} onClick={() => void changeToolPath(id, false)} aria-label={`Elegir archivo para ${label}`}>Elegir archivo</button>
                  {(path?.selected || !path) && isDesktop && <button className="button secondary" disabled={changingTool} onClick={() => void changeToolPath(id, true)} aria-label={`Restaurar detección automática para ${label}`}>Restaurar automático</button>}
                </div>
              </div>;
            })}
          </div>
          {toolError && <p className="tool-error" role="alert">{toolError}</p>}
        </section>
        <section className="setting-section">
          <h2>Apariencia</h2>
          <div className="theme-options">
            {themes.map(item => <button key={item.id} className={`theme-option ${theme === item.id ? "chosen" : ""}`} aria-pressed={theme === item.id} onClick={() => setTheme(item.id)}>
              <span className="theme-preview" data-theme={item.id} aria-hidden="true"><i/><i/><i/></span>
              <span>{item.dark ? <Moon size={15}/> : <Sun size={15}/>} {item.label}</span>
              {theme === item.id && <Check size={15} aria-hidden="true"/>}
            </button>)}
          </div>
        </section>
        <section className="setting-section">
          <h2>Diagnóstico</h2>
          <p>Consulta la versión de ADB, las rutas configuradas y los dispositivos conectados.</p>
          <div className="diagnostic-box">
            <button className="button secondary" onClick={() => void run("diagnostic", () => call<unknown>("get_diagnostics"), value => setDiagnostic(JSON.stringify(value, null, 2)))} disabled={!isDesktop || busy.diagnostic || changingTool}>
              {busy.diagnostic ? <LoaderCircle className="spin" size={15}/> : <Activity size={15}/>} Ejecutar diagnóstico
            </button>
            {diagnostic && <pre>{diagnostic}</pre>}
          </div>
        </section>
      </div>}
      </div></section>
    </main>
    {dialog && <ConnectionDialog draft={dialog} close={()=>setDialog(null)} connected={()=>{
      setDialog(null);go("devices");void refresh();toast("Dispositivo conectado","success");
    }}/>}
    <div className="toast-stack">{toasts.map(t=><div key={t.id} className={`toast ${t.kind}`}><span>{t.kind==="success"?<Check size={16}/>:t.kind==="error"?<X size={16}/>:<Activity size={16}/>}</span>{t.text}</div>)}</div>
  </div>
}

function Empty({title,text,action,actionLabel}:{title:string;text:string;action?:()=>void;actionLabel?:string}){return <div className="empty-state"><div className="empty-mark"><Smartphone size={22}/></div><h3>{title}</h3><p>{text}</p>{action&&<button className="button secondary" onClick={action}><Search size={15}/>{actionLabel||"Buscar"}</button>}</div>}
function DeviceList({devices,busy,action,empty,emptyAction}:{devices:Device[];busy:Record<string,boolean>;action:(key:string,cmd:string,args:Record<string,unknown>,success:string)=>void;empty:string;emptyAction:()=>void}){return devices.length?<div className="device-list">{devices.map(d=><div className="device-row" key={d.serial}><div className="device-glyph"><Smartphone size={20}/></div><div className="device-name"><strong>{d.model||d.serial}</strong><span>{d.serial}</span></div><span className="device-transport"><i/> {d.transport==="wireless"?"Wireless":"USB"}</span><span className="device-state connected-state">{d.state==="device"?"Conectado":d.state}</span><button className="button small secondary" onClick={()=>action("scrcpy","start_scrcpy",{serial:d.serial},`scrcpy abierto para ${d.model||d.serial}`)} disabled={busy.scrcpy}>{busy.scrcpy?<LoaderCircle className="spin" size={14}/>:<Monitor size={14}/>} Abrir pantalla</button><button className="icon-button row-more" onClick={()=>action("disconnect","disconnect_device",{serial:d.serial},`Desconectado: ${d.serial}`)} aria-label="Desconectar"><ArrowDownToLine size={16}/></button></div>)}</div>:<Empty title="Sin dispositivos conectados" text={empty} action={emptyAction} actionLabel="Buscar dispositivos"/>}

type ConnectionDraft = {pair:boolean; ip?:string; port?:number|null; pairingPort?:number|null; failed?:boolean};

function ConnectionDialog({draft,close,connected}:{draft:ConnectionDraft;close:()=>void;connected:()=>void}) {
  const [pair,setPair] = useState(draft.pair);
  const [ip,setIp] = useState(draft.ip ?? "");
  const [port,setPort] = useState(String(draft.port ?? (draft.pair ? "" : "5555")));
  const [pairPort,setPairPort] = useState(String(draft.pairingPort ?? ""));
  const [code,setCode] = useState("");
  const [pending,setPending] = useState(false);
  const [message,setMessage] = useState(draft.failed ? "No se pudo conectar. Si es la primera vez, vincula el celular con un código." : "");
  const [pairedIp,setPairedIp] = useState("");
  const address = ip.trim();
  const validIp = address.split(".").length===4 && address.split(".").every(n=>/^(0|[1-9][0-9]{0,2})$/.test(n) && Number(n)<=255);
  const validPort = (v:string) => /^[0-9]{1,5}$/.test(v) && Number(v)>0 && Number(v)<=65535;

  async function submit() {
    if (pending) return;
    if (!validIp) return setMessage("Introduce una dirección IPv4 válida.");
    if (!validPort(pair ? pairPort : port)) return setMessage("El puerto debe estar entre 1 y 65535.");
    if (pair && !/^[0-9]{6}$/.test(code)) return setMessage("Introduce los seis dígitos del código.");
    setPending(true);
    setMessage("");
    try {
      if (pair) {
        await call<string>("pair_device",{ip:address,port:Number(pairPort),code});
        setCode("");
        setPairedIp(address);
        setPair(false);
        const knownPort = draft.ip===address ? draft.port : null;
        setPort(knownPort ? String(knownPort) : "");
        if (!knownPort) return;
        await call<string>("connect_device",{ip:address,port:knownPort});
      } else {
        await call<string>("connect_device",{ip:address,port:Number(port)});
      }
      connected();
    } catch (error) {
      setMessage(String(error));
    } finally {
      setPending(false);
    }
  }

  return <div className="modal-backdrop" onClick={()=>!pending && close()}>
    <form className="modal connection-dialog" role="dialog" aria-modal="true" aria-labelledby="connection-title"
      onClick={e=>e.stopPropagation()} onSubmit={e=>{e.preventDefault();void submit()}}
      onKeyDown={e=>{if(e.key==="Escape" && !pending) close()}}>
      <button type="button" className="icon-button modal-close" disabled={pending} onClick={close} aria-label="Cerrar"><X size={17}/></button>
      <span className="eyebrow">ANDROID · DEPURACIÓN INALÁMBRICA</span>
      <h2 id="connection-title">{pair ? "Vincular con código" : "Conexión manual"}</h2>
      {!pair && pairedIp===address && pairedIp && <p className="pair-success" role="status">Vinculación completada.</p>}
      <p>{pair ? "En Android, abre Depuración inalámbrica y toca Vincular dispositivo con código de vinculación. Mantén esa ventana abierta." : "Usa la dirección IP y el puerto de la pantalla principal de Depuración inalámbrica. El puerto de conexión puede ser distinto al de vinculación."}</p>
      <label>Dirección IP<input autoFocus disabled={pending} value={ip} onChange={e=>setIp(e.target.value)} placeholder="192.168.1.42" required/></label>
      <label>{pair ? "Puerto de vinculación" : "Puerto de conexión"}<input key={String(pair)} disabled={pending} value={pair ? pairPort : port} onChange={e=>(pair ? setPairPort : setPort)(e.target.value)} inputMode="numeric" maxLength={5} required/></label>
      {pair && <label>Código de vinculación<input disabled={pending} value={code} onChange={e=>setCode(e.target.value)} inputMode="numeric" maxLength={6} placeholder="6 dígitos" autoComplete="off" required/></label>}
      {message && <p role="alert">{message}</p>}
      <button className="button primary full-button" disabled={pending}>{pending && <LoaderCircle className="spin" size={16}/>}{pair ? (pending ? "Vinculando…" : "Vincular") : (pending ? "Conectando…" : "Conectar")}</button>
      <button type="button" className="text-button" disabled={pending} onClick={()=>{setPair(!pair);setCode("");setMessage("")}}>{pair ? "Ya está vinculado · Conectar" : "Vincular con código"}</button>
    </form>
  </div>;
}
