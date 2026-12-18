//! Zugriff auf die FRITZ!Box.
//!
//! Zwei Schnittstellen werden kombiniert:
//!
//! * TR-064 (SOAP, Port 49000, Digest-Auth) – offizielle AVM-Schnittstelle für
//!   Verbindungsdaten, Geräte (Hosts), WLAN und das Ereignisprotokoll.
//! * Die Weboberfläche (login_sid.lua + data.lua/query.lua) – für Daten, die es nur dort
//!   gibt: DOCSIS-Kanalinformationen, Onlinezähler, DNS-Server, Systemwerte.

use crate::backend::Backend;
use crate::dnsproviders;
use crate::http::{urlencode, Client};
use crate::model::*;
use crate::parse::{self, jstr, Fields};
use regex::Regex;
use serde_json::{json, Map, Value};
use std::collections::HashMap;
use std::sync::Mutex;
use std::time::Instant;

const TR064_PORT: u16 = 49000;
const DSLFORUM: &str = "urn:dslforum-org:service:";
const EMPTY_SID: &str = "0000000000000000";
/// Seiten der Weboberfläche (z. B. Onlinezähler) brauchen teils lange
const WEB_TIMEOUT: f64 = 45.0;

/// Fehlermeldung um den betroffenen Bereich ergänzen (hilft bei der Fehlersuche).
fn context(e: FritzError, what: &str) -> FritzError {
    match e {
        FritzError::Timeout(m) => FritzError::Timeout(format!("{m} ({what})")),
        FritzError::General(m) => FritzError::General(format!("{m} ({what})")),
        other => other,
    }
}

fn xml_escape(s: &str) -> String {
    s.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
}

pub struct FritzBox {
    pub host: String,
    user: Mutex<String>,
    password: String,
    timeout: f64,
    client: Client,
    services: Mutex<Option<HashMap<String, (String, String)>>>,
    sid: Mutex<Option<String>>,
    /// Die Weboberfläche verträgt parallele Anfragen schlecht -> nacheinander.
    web_lock: Mutex<()>,
    rate_sample: Mutex<Option<(Instant, u64, u64)>>,
    raw: Mutex<Map<String, Value>>,
    ptr_cache: Mutex<HashMap<String, Option<String>>>,
    dns_probe: Mutex<HashMap<String, bool>>,
}

impl FritzBox {
    pub fn new(host: &str, user: &str, password: &str) -> Self {
        let mut h = host.trim().to_string();
        if h.is_empty() {
            h = "fritz.box".into();
        }
        let h = Regex::new(r"^https?://")
            .unwrap()
            .replace(&h, "")
            .trim_end_matches('/')
            .to_string();
        FritzBox {
            host: h,
            user: Mutex::new(user.trim().to_string()),
            password: password.to_string(),
            timeout: 10.0,
            client: Client::new(),
            services: Mutex::new(None),
            sid: Mutex::new(None),
            web_lock: Mutex::new(()),
            rate_sample: Mutex::new(None),
            raw: Mutex::new(Map::new()),
            ptr_cache: Mutex::new(HashMap::new()),
            dns_probe: Mutex::new(HashMap::new()),
        }
    }

    fn user(&self) -> String {
        self.user.lock().unwrap().clone()
    }

    fn set_raw(&self, key: &str, v: Value) {
        self.raw.lock().unwrap().insert(key.into(), v);
    }

    // ------------------------------------------------------------------ HTTP
    fn web_base(&self) -> String {
        format!("http://{}", self.host)
    }

    fn tr64_base(&self) -> String {
        // „fritz.box:8080“ -> nur den Hostnamen für TR-064 verwenden
        let mut host = self.host.clone();
        if host.starts_with('[') {
            if let Some(i) = host.find(']') {
                host.truncate(i + 1);
            }
        } else if host.matches(':').count() == 1 {
            host = host.split(':').next().unwrap_or("").to_string();
        } else if host.matches(':').count() > 1 {
            host = format!("[{host}]"); // nackte IPv6-Adresse
        }
        format!("http://{host}:{TR064_PORT}")
    }

    fn request(
        &self,
        url: &str,
        body: Option<&[u8]>,
        headers: &[(&str, String)],
        timeout: Option<f64>,
    ) -> Result<String> {
        let user = self.user();
        let auth = url
            .starts_with(&self.tr64_base())
            .then_some((user.as_str(), self.password.as_str()));
        self.client.request(
            url,
            body,
            headers,
            timeout.unwrap_or(self.timeout),
            auth,
            &self.host,
        )
    }

    fn http_form(
        &self,
        url: &str,
        form: Option<&[(&str, &str)]>,
        timeout: Option<f64>,
    ) -> Result<String> {
        match form {
            Some(f) => {
                let body = urlencode(f);
                self.request(
                    url,
                    Some(body.as_bytes()),
                    &[("Content-Type", "application/x-www-form-urlencoded".into())],
                    timeout,
                )
            }
            None => self.request(url, None, &[], timeout),
        }
    }

    // --------------------------------------------------------------- TR-064
    fn load_services(&self) -> Result<HashMap<String, (String, String)>> {
        let mut guard = self.services.lock().unwrap();
        if let Some(s) = guard.as_ref() {
            return Ok(s.clone());
        }
        let base = self.tr64_base();
        let mut services = HashMap::new();
        for desc in ["tr64desc.xml", "igddesc.xml"] {
            let xml = match self.request(&format!("{base}/{desc}"), None, &[], None) {
                Ok(x) => x,
                Err(FritzError::NotSupported(_)) => continue,
                Err(e) => {
                    if desc == "tr64desc.xml" {
                        if e.is_auth() {
                            return Err(e);
                        }
                        return general(format!(
                            "TR-064 unter {base} nicht erreichbar. Ist „Zugriff für Anwendungen zulassen“ \
                             (Heimnetz › Netzwerk › Netzwerkeinstellungen) aktiviert?"));
                    }
                    continue;
                }
            };
            let Ok(doc) = roxmltree::Document::parse(&xml) else {
                continue;
            };
            for svc in doc
                .descendants()
                .filter(|n| n.is_element() && n.tag_name().name() == "service")
            {
                let f = parse::xml_fields(svc);
                let (st, cu) = (f.s("serviceType"), f.s("controlURL"));
                if !st.is_empty() && !cu.is_empty() && !services.contains_key(&st) {
                    services.insert(st, (base.clone(), cu));
                }
            }
        }
        *guard = Some(services.clone());
        Ok(services)
    }

    fn service_type(service: &str) -> String {
        if service.starts_with("urn:") {
            service.to_string()
        } else {
            format!("{DSLFORUM}{service}")
        }
    }

    pub fn has(&self, service: &str) -> Result<bool> {
        Ok(self
            .load_services()?
            .contains_key(&Self::service_type(service)))
    }

    pub fn call(&self, service: &str, action: &str, args: &[(&str, String)]) -> Result<Fields> {
        let st = Self::service_type(service);
        let Some((base, control)) = self.load_services()?.get(&st).cloned() else {
            return Err(FritzError::NotSupported(format!(
                "Dienst {service} nicht vorhanden"
            )));
        };
        let arg_xml: String = args
            .iter()
            .map(|(k, v)| format!("<{k}>{}</{k}>", xml_escape(v)))
            .collect();
        let body = format!(
            r#"<?xml version="1.0" encoding="utf-8"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:{action} xmlns:u="{st}">{arg_xml}</u:{action}></s:Body></s:Envelope>"#
        );
        let headers = [
            ("Content-Type", r#"text/xml; charset="utf-8""#.to_string()),
            ("SOAPAction", format!(r#""{st}#{action}""#)),
        ];
        let xml = self.request(&(base + &control), Some(body.as_bytes()), &headers, None)?;
        let doc = parse::parse_xml(&xml)?;
        let want = format!("{action}Response");
        Ok(doc
            .descendants()
            .find(|n| n.is_element() && n.tag_name().name() == want)
            .map(parse::xml_fields)
            .unwrap_or_default())
    }

    /// Wie call(), aber „gibt es nicht“ ergibt leere Felder.
    fn try_call(&self, service: &str, action: &str) -> Result<Fields> {
        match self.call(service, action, &[]) {
            Err(FritzError::NotSupported(_)) => Ok(Fields::default()),
            other => other,
        }
    }

    // ------------------------------------------------------------ Web-Login
    fn login_page(&self, form: Option<&[(&str, &str)]>) -> Result<String> {
        self.http_form(
            &format!("{}/login_sid.lua?version=2", self.web_base()),
            form,
            None,
        )
    }

    fn users_from(xml: &str) -> Vec<(String, bool)> {
        roxmltree::Document::parse(xml)
            .map(|doc| {
                doc.descendants()
                    .filter(|n| n.is_element() && n.tag_name().name() == "User")
                    .map(|n| {
                        (
                            n.text().unwrap_or("").trim().to_string(),
                            n.attribute("last") == Some("1"),
                        )
                    })
                    .collect()
            })
            .unwrap_or_default()
    }

    fn pick_user(users: &[(String, bool)]) -> String {
        users
            .iter()
            .find(|(_, last)| *last)
            .or(users.first())
            .map(|(u, _)| u.clone())
            .unwrap_or_default()
    }

    fn challenge_response(&self, challenge: &str) -> String {
        if challenge.starts_with("2$") {
            let p: Vec<&str> = challenge.split('$').collect();
            if p.len() == 5 {
                let (it1, salt1, it2, salt2) = (
                    p[1].parse().unwrap_or(1),
                    p[2],
                    p[3].parse().unwrap_or(1),
                    p[4],
                );
                let mut h1 = [0u8; 32];
                pbkdf2::pbkdf2_hmac::<sha2::Sha256>(
                    self.password.as_bytes(),
                    &hex::decode(salt1).unwrap_or_default(),
                    it1,
                    &mut h1,
                );
                let mut h2 = [0u8; 32];
                pbkdf2::pbkdf2_hmac::<sha2::Sha256>(
                    &h1,
                    &hex::decode(salt2).unwrap_or_default(),
                    it2,
                    &mut h2,
                );
                return format!("{salt2}${}", hex::encode(h2));
            }
        }
        let text: String = format!("{challenge}-{}", self.password)
            .chars()
            .map(|c| if (c as u32) < 256 { c } else { '.' })
            .collect();
        let utf16: Vec<u8> = text.encode_utf16().flat_map(|u| u.to_le_bytes()).collect();
        format!("{challenge}-{}", crate::http::md5_hex(&utf16))
    }

    fn login(&self) -> Result<String> {
        let child_text = |xml: &str, tag: &str| -> String {
            roxmltree::Document::parse(xml)
                .ok()
                .and_then(|d| {
                    d.root_element()
                        .children()
                        .find(|n| n.has_tag_name(tag))
                        .and_then(|n| n.text().map(String::from))
                })
                .unwrap_or_default()
        };
        let mut page = self.login_page(None)?;
        parse::parse_xml(&page)?;
        let block = parse::int_str(&child_text(&page, "BlockTime")).unwrap_or(0);
        if block > 0 {
            if block > 15 {
                return Err(FritzError::Auth(format!(
                    "Anmeldung nach Fehlversuchen für {block} Sekunden gesperrt."
                )));
            }
            std::thread::sleep(std::time::Duration::from_secs(block as u64));
            page = self.login_page(None)?;
        }
        if self.user().is_empty() {
            *self.user.lock().unwrap() = Self::pick_user(&Self::users_from(&page));
        }
        let challenge = child_text(&page, "Challenge");
        let response = self.challenge_response(&challenge);
        let user = self.user();
        let page = self.login_page(Some(&[
            ("username", user.as_str()),
            ("response", response.as_str()),
        ]))?;
        let sid = child_text(&page, "SID");
        if sid.is_empty() || sid == EMPTY_SID {
            return Err(FritzError::Auth("Anmeldung an der Weboberfläche fehlgeschlagen – Benutzername oder Passwort prüfen.".into()));
        }
        Ok(sid)
    }

    fn session(&self, renew: bool) -> Result<String> {
        let mut sid = self.sid.lock().unwrap();
        if renew || sid.is_none() {
            *sid = Some(self.login()?);
        }
        Ok(sid.clone().unwrap())
    }

    /// Seite der Weboberfläche als JSON. Anfragen laufen nacheinander, bei Zeitüberschreitung
    /// wird einmal wiederholt, bei abgelaufener Sitzung neu angemeldet.
    pub fn data_lua(&self, page: &str, params: &[(&str, &str)]) -> Result<Value> {
        let _web = self.web_lock.lock().unwrap();
        let mut last_err = String::new();
        let (mut renew, mut timeouts) = (0, 0);
        for _ in 0..4 {
            let sid = self.session(renew > 0)?;
            let mut form: Vec<(&str, &str)> = vec![
                ("xhr", "1"),
                ("sid", &sid),
                ("lang", "de"),
                ("page", page),
                ("xhrId", "all"),
                ("no_sidrenew", ""),
            ];
            form.extend_from_slice(params);
            let text = match self.http_form(
                &format!("{}/data.lua", self.web_base()),
                Some(&form),
                Some(WEB_TIMEOUT),
            ) {
                Ok(t) => t,
                Err(FritzError::Timeout(m)) => {
                    timeouts += 1;
                    last_err = m.clone();
                    if timeouts > 1 {
                        return Err(FritzError::Timeout(format!(
                            "{m} (Seite „{page}“, zweimal versucht)"
                        )));
                    }
                    continue;
                }
                Err(e) => return Err(e),
            };
            match serde_json::from_str::<Value>(&text) {
                Ok(js @ Value::Object(_)) => return Ok(js),
                Ok(_) => {}
                Err(_) => {
                    // HTML-Loginseite = Sitzung abgelaufen, oder Seite umgebaut
                    let snippet: String = text.trim().chars().take(2000).collect();
                    {
                        let mut raw = self.raw.lock().unwrap();
                        let e = raw
                            .entry("Antworten ohne JSON")
                            .or_insert_with(|| json!({}));
                        if let Some(m) = e.as_object_mut() {
                            m.insert(
                                page.into(),
                                Value::String(if snippet.is_empty() {
                                    "(leere Antwort)".into()
                                } else {
                                    snippet.clone()
                                }),
                            );
                        }
                    }
                    last_err = if snippet.is_empty() {
                        "leere Antwort".into()
                    } else {
                        "HTML statt JSON".into()
                    };
                    renew += 1;
                    if renew > 1 {
                        break;
                    }
                }
            }
        }
        general(format!(
            "Die Weboberfläche lieferte für „{page}“ keine Daten ({last_err})."
        ))
    }

    /// ctlmgr-Werte über /query.lua (alte, aber weiter unterstützte Schnittstelle).
    pub fn query_lua(&self, paths: &[(String, String)]) -> Result<Value> {
        let _web = self.web_lock.lock().unwrap();
        for attempt in 0..2 {
            let sid = self.session(attempt > 0)?;
            let mut params: Vec<(&str, &str)> = vec![("sid", &sid)];
            params.extend(paths.iter().map(|(k, v)| (k.as_str(), v.as_str())));
            let text = self.request(
                &format!("{}/query.lua?{}", self.web_base(), urlencode(&params)),
                None,
                &[],
                Some(WEB_TIMEOUT),
            )?;
            if let Ok(js) = serde_json::from_str::<Value>(&text) {
                return Ok(js);
            }
        }
        general("query.lua lieferte kein JSON")
    }

    /// REST-Schnittstelle der neuen Weboberfläche (FRITZ!OS 8, /api/v0/…).
    pub fn rest_get(&self, path: &str) -> Result<Value> {
        let _web = self.web_lock.lock().unwrap();
        let path = path.trim_start_matches('/');
        for attempt in 0..2 {
            let sid = self.session(attempt > 0)?;
            let text = match self.request(
                &format!("{}/api/v0/{path}", self.web_base()),
                None,
                &[
                    ("AUTHORIZATION", format!("AVM-SID {sid}")),
                    ("Accept", "application/json".into()),
                ],
                Some(WEB_TIMEOUT),
            ) {
                Ok(t) => t,
                Err(FritzError::Auth(_)) if attempt == 0 => continue,
                Err(e) => return Err(e),
            };
            return serde_json::from_str(&text)
                .or_else(|_| general(format!("/api/v0/{path} lieferte kein JSON")));
        }
        general(format!("/api/v0/{path}: Anmeldung abgelehnt"))
    }

    /// FRITZ!NAS-Schnittstelle (/nas/api/data.lua, c=files&a=browse) – liefert diskInfo.
    fn nas_browse(&self, path: &str) -> Result<Value> {
        let _web = self.web_lock.lock().unwrap();
        for attempt in 0..2 {
            let sid = self.session(attempt > 0)?;
            let text = self.http_form(
                &format!("{}/nas/api/data.lua", self.web_base()),
                Some(&[
                    ("sid", &sid),
                    ("c", "files"),
                    ("a", "browse"),
                    ("path", path),
                    ("limit", "100"),
                    ("sorting", "+filename"),
                ]),
                Some(WEB_TIMEOUT),
            )?;
            let Ok(js) = serde_json::from_str::<Value>(&text) else {
                continue;
            };
            if let Some(err) = js.get("error").filter(|e| !e.is_null()) {
                if err.get("code").map(jstr).as_deref() == Some("5") && attempt == 0 {
                    continue; // keine Sitzung
                }
                let msg = err
                    .get("message")
                    .map(jstr)
                    .filter(|m| !m.is_empty())
                    .unwrap_or_else(|| err.to_string());
                return general(format!("FRITZ!NAS: {msg}"));
            }
            return Ok(js);
        }
        general("FRITZ!NAS lieferte keine gültige Antwort – hat der Benutzer das Recht „Zugang zu NAS-Inhalten“?")
    }

    fn conn_service(&self) -> Result<Option<&'static str>> {
        for svc in ["WANIPConnection:1", "WANPPPConnection:1"] {
            if self.has(svc)? {
                return Ok(Some(svc));
            }
        }
        Ok(None)
    }

    // ------------------------------------------------------------------ DNS
    fn get_dns(&self) -> Result<DnsInfo> {
        let keys = [
            (
                "servers",
                "dnsserver:status/dnsserver/list(addr,domains,dot,state)",
            ),
            ("dot_enabled", "dnscfg:settings/dns_over_tls_enabled"),
            ("dot_fqdns", "dnscfg:settings/dns_over_tls_fqdns"),
            ("dot_strict", "dnscfg:settings/dns_over_tls_strict"),
            ("dot_fallback", "dnscfg:settings/dns_over_tls_udp_fallback"),
            ("v4_first", "dnscfg:settings/ipv4_firstdns"),
            ("v4_second", "dnscfg:settings/ipv4_seconddns"),
            ("v6_first", "ipv6:settings/first_dns"),
            ("v6_second", "ipv6:settings/second_dns"),
        ];
        let js = self.query_lua(
            &keys
                .iter()
                .map(|(k, v)| (k.to_string(), v.to_string()))
                .collect::<Vec<_>>(),
        )?;
        self.set_raw("DNS", js.clone());
        let mut result = parse::parse_dns(&js);
        // FRITZ!OS 8.25 lässt das Feld „dot“ leer – die Weboberfläche kennt die Kennzeichnung aber.
        if result.servers.iter().any(|s| s.dot.is_none()) {
            let flags = self.dns_dot_flags()?;
            for s in result.servers.iter_mut() {
                if s.dot.is_none() {
                    if let Some(f) = flags.get(&s.addr.to_lowercase()).and_then(Value::as_bool) {
                        s.dot = Some(f);
                        s.dot_source = "weboberfläche".into();
                    }
                }
            }
        }
        parse::apply_dot_duplicates(&mut result);
        // Betreiber: bekannte Anbieter aus der Liste, sonst Reverse-DNS (gecacht)
        let mut cache = self.ptr_cache.lock().unwrap().clone();
        dnsproviders::annotate(&mut result.servers, &mut cache, true);
        *self.ptr_cache.lock().unwrap() = cache;
        Ok(result)
    }

    /// addr -> true/false aus Seiten der Weboberfläche, sofern dort vorhanden.
    fn dns_dot_flags(&self) -> Result<Map<String, Value>> {
        let mut flags = Map::new();
        let mut log = Map::new();
        for (name, page) in [
            ("data.lua?page=netMoni", "netMoni"),
            ("data.lua?page=dnsSrv", "dnsSrv"),
        ] {
            if self.dns_probe.lock().unwrap().get(name) == Some(&false) {
                continue; // in dieser Sitzung schon ohne Ergebnis
            }
            let js = match self.data_lua(page, &[]) {
                Ok(js) => js,
                Err(e @ FritzError::Auth(_)) => return Err(e),
                Err(e) => {
                    log.insert(name.into(), Value::String(e.to_string()));
                    self.dns_probe.lock().unwrap().insert(name.into(), false);
                    continue;
                }
            };
            let found = parse::find_dot_flags(&js);
            log.insert(
                name.into(),
                if found.is_empty() {
                    json!({"antwort": parse::shorten(&js, 0)})
                } else {
                    json!({"gefunden": found})
                },
            );
            self.dns_probe
                .lock()
                .unwrap()
                .insert(name.into(), !found.is_empty());
            for (a, f) in found {
                flags.entry(a).or_insert(f);
            }
        }
        if !log.is_empty() {
            self.set_raw("DNS-Quellen", Value::Object(log));
        }
        Ok(flags)
    }

    // ------------------------------------------------------------- Speicher
    fn storage(&self) -> (Vec<Storage>, Value) {
        let mut out: Vec<Storage> = Vec::new();
        let mut log = Map::new();
        let disk = |info: Option<&Value>, name: String, kind: String, out: &mut Vec<Storage>| {
            let Some(info) = info.and_then(Value::as_object) else {
                return;
            };
            let g = |k: &str| info.get(k).and_then(parse::to_int);
            let (total, mut used, mut free) = (g("total"), g("used"), g("free"));
            if used.is_none() {
                if let (Some(t), Some(f)) = (total, free) {
                    used = Some(t - f);
                }
            }
            if free.is_none() {
                if let (Some(t), Some(u)) = (total, used) {
                    free = Some(t - u);
                }
            }
            if let Some(t) = total.filter(|t| *t != 0) {
                if !out.iter().any(|o| o.total == t && o.used == used) {
                    out.push(Storage {
                        name,
                        kind,
                        total: t,
                        used,
                        free,
                    });
                }
            }
        };
        // 1. FRITZ!NAS (funktioniert auch mit FRITZ!OS 8)
        match self.nas_browse("/") {
            Ok(root) => {
                let dirs: Vec<Value> = root
                    .get("directories")
                    .and_then(Value::as_array)
                    .cloned()
                    .unwrap_or_default();
                log.insert("nas /".into(), json!({"diskInfo": root.get("diskInfo"),
                    "ordner": dirs.iter().map(|d| json!([d.get("path"), d.get("storageType")])).collect::<Vec<_>>()}));
                let internal = dirs.is_empty()
                    || dirs.iter().any(|d| {
                        d.get("storageType").map(jstr).as_deref() == Some("internal_storage")
                    });
                disk(
                    root.get("diskInfo"),
                    if internal {
                        "Interner Speicher"
                    } else {
                        "FRITZ!NAS"
                    }
                    .into(),
                    if internal { "FRITZ!Box" } else { "" }.into(),
                    &mut out,
                );
                for d in &dirs {
                    let st = d.get("storageType").map(jstr).unwrap_or_default();
                    if st.is_empty() || st == "internal_storage" {
                        continue;
                    }
                    let path = d
                        .get("path")
                        .map(jstr)
                        .filter(|p| !p.is_empty())
                        .unwrap_or_else(|| "/".into());
                    match self.nas_browse(&path) {
                        Ok(sub) => {
                            log.insert(
                                format!("nas {path}"),
                                json!({"diskInfo": sub.get("diskInfo")}),
                            );
                            let name = d
                                .get("filename")
                                .map(jstr)
                                .filter(|n| !n.is_empty())
                                .unwrap_or_else(|| path.clone());
                            let kind = parse::lookup(parse::STORAGE_TYPES, &st)
                                .map(String::from)
                                .unwrap_or(st.clone());
                            disk(sub.get("diskInfo"), name, kind, &mut out);
                        }
                        Err(e) => {
                            log.insert(format!("nas {path}"), Value::String(e.to_string()));
                        }
                    }
                }
            }
            Err(e) => {
                log.insert("nas /".into(), Value::String(e.to_string()));
            }
        }
        // 2. ältere FRITZ!OS: ctlmgr über query.lua
        if out.is_empty() {
            let fields = "name,type,capacity,size,free,usedspace,used,usable";
            match self.query_lua(&[(
                "parts".into(),
                format!("ctlusb:settings/storage-part/list({fields})"),
            )]) {
                Ok(js) => {
                    for p in js
                        .get("parts")
                        .and_then(Value::as_array)
                        .into_iter()
                        .flatten()
                    {
                        let Some(o) = p.as_object() else { continue };
                        let pick = |ks: &[&str]| {
                            ks.iter()
                                .filter_map(|k| o.get(*k))
                                .find(|v| !parse::is_blank(Some(v)))
                                .cloned()
                                .unwrap_or(Value::Null)
                        };
                        let info = json!({"total": pick(&["capacity", "size"]), "free": o.get("free"), "used": pick(&["usedspace", "used"])});
                        let name = o
                            .get("name")
                            .map(jstr)
                            .filter(|n| !n.is_empty())
                            .unwrap_or_else(|| "Speicher".into());
                        disk(
                            Some(&info),
                            name,
                            o.get("type").map(jstr).unwrap_or_default(),
                            &mut out,
                        );
                    }
                    log.insert("query.lua ctlusb".into(), js);
                }
                Err(e) => {
                    log.insert("query.lua ctlusb".into(), Value::String(e.to_string()));
                }
            }
        }
        (out, Value::Object(log))
    }

    fn usage_query_lua(&self) -> Result<(Value, Value)> {
        let fields = [
            "BytesSentHigh",
            "BytesSentLow",
            "BytesReceivedHigh",
            "BytesReceivedLow",
            "PhyConnTimeOutgoing",
            "OutgoingCalls",
        ];
        let mut paths = Vec::new();
        for (per, _) in parse::PERIODS {
            for f in fields {
                paths.push((format!("{per}_{f}"), format!("inetstat:status/{per}/{f}")));
            }
        }
        let js = self.query_lua(&paths)?;
        let mut data = Map::new();
        for (per, _) in parse::PERIODS {
            let get = |f: &str| js.get(format!("{per}_{f}")).map(jstr).unwrap_or_default();
            if fields[..4].iter().all(|f| get(f).trim().is_empty()) {
                continue;
            }
            let secs = parse::int_str(&get("PhyConnTimeOutgoing"));
            data.insert(per.to_string(), json!({
                "BytesSentHigh": get("BytesSentHigh"), "BytesSentLow": get("BytesSentLow"),
                "BytesReceivedHigh": get("BytesReceivedHigh"), "BytesReceivedLow": get("BytesReceivedLow"),
                "OnlineTime": secs.map(|s| s / 60),   // Minuten
                "Connections": get("OutgoingCalls"),
            }));
        }
        Ok((js, Value::Object(data)))
    }
}

impl Backend for FritzBox {
    fn connect(&self) -> Result<String> {
        if self.user().is_empty() {
            if let Ok(page) = self.login_page(None) {
                *self.user.lock().unwrap() = Self::pick_user(&Self::users_from(&page));
            }
        }
        self.load_services()?;
        let info = self.call("DeviceInfo:1", "GetInfo", &[])?;
        Ok(info
            .get("NewModelName")
            .filter(|s| !s.is_empty())
            .unwrap_or("FRITZ!Box")
            .to_string())
    }

    fn get_connection(&self) -> Result<Connection> {
        let dev = self.call("DeviceInfo:1", "GetInfo", &[])?;
        let link = self.try_call("WANCommonInterfaceConfig:1", "GetCommonLinkProperties")?;
        let mut c = Connection {
            model: dev.s("NewModelName"),
            firmware: dev.s("NewSoftwareVersion"),
            hardware: dev.s("NewHardwareVersion"),
            serial: dev.s("NewSerialNumber"),
            box_uptime: dev.int0("NewUpTime"),
            access_type: link.s("NewWANAccessType"),
            physical_status: link.s("NewPhysicalLinkStatus"),
            max_down: link.int0("NewLayer1DownstreamMaxBitRate"), // bit/s
            max_up: link.int0("NewLayer1UpstreamMaxBitRate"),
            ..Default::default()
        };
        if let Some(conn) = self.conn_service()? {
            let st = self.try_call(conn, "GetStatusInfo")?;
            c.status = st.s("NewConnectionStatus");
            c.uptime = st.int0("NewUptime");
            c.last_error = st.s("NewLastConnectionError");
            c.ipv4 = self
                .try_call(conn, "GetExternalIPAddress")?
                .s("NewExternalIPAddress");
            c.ipv6 = self
                .try_call(conn, "X_AVM_DE_GetExternalIPv6Address")?
                .s("NewExternalIPv6Address");
            let pfx = self.try_call(conn, "X_AVM_DE_GetIPv6Prefix")?;
            if !pfx.s("NewIPv6Prefix").is_empty() {
                c.ipv6_prefix = format!("{}/{}", pfx.s("NewIPv6Prefix"), pfx.s("NewPrefixLength"));
            }
            let dns_list = |f: Fields| -> Vec<String> {
                let mut v: Vec<(String, String)> =
                    f.0.into_iter()
                        .filter(|(k, v)| !v.is_empty() && k.contains("DNS"))
                        .collect();
                v.sort();
                v.into_iter().map(|(_, v)| v).collect()
            };
            c.dns4 = dns_list(self.try_call(conn, "X_AVM_DE_GetDNSServer")?);
            c.dns6 = dns_list(self.try_call(conn, "X_AVM_DE_GetIPv6DNSServer")?);
        }
        parse::normalize_addresses(&mut c);
        c.dns = match self.get_dns() {
            Ok(d) => d,
            Err(e @ FritzError::Auth(_)) => return Err(e),
            Err(e) => DnsInfo {
                error: Some(e.to_string()),
                ..Default::default()
            },
        };
        self.set_raw(
            "Verbindung",
            serde_json::to_value(&c).unwrap_or(Value::Null),
        );
        Ok(c)
    }

    fn get_rates(&self) -> Result<Rates> {
        let igd = "urn:schemas-upnp-org:service:WANCommonInterfaceConfig:1";
        if self.has(igd)? {
            if let Ok(a) = self.call(igd, "GetAddonInfos", &[]) {
                let total = |k64: &str, k: &str| {
                    a.get(k64)
                        .filter(|v| !v.is_empty())
                        .or(a.get(k))
                        .and_then(parse::int_str)
                        .unwrap_or(0)
                        .max(0) as u64
                };
                return Ok(Rates {
                    rx_rate: a.int0("NewByteReceiveRate") as f64,
                    tx_rate: a.int0("NewByteSendRate") as f64,
                    rx_total: total("NewX_AVM_DE_TotalBytesReceived64", "NewTotalBytesReceived"),
                    tx_total: total("NewX_AVM_DE_TotalBytesSent64", "NewTotalBytesSent"),
                });
            }
        }
        // Fallback: Zähler über TR-064 und Rate selbst aus der Differenz bilden.
        let rx = self
            .try_call("WANCommonInterfaceConfig:1", "GetTotalBytesReceived")?
            .int0("NewTotalBytesReceived")
            .max(0) as u64;
        let tx = self
            .try_call("WANCommonInterfaceConfig:1", "GetTotalBytesSent")?
            .int0("NewTotalBytesSent")
            .max(0) as u64;
        let now = Instant::now();
        let mut sample = self.rate_sample.lock().unwrap();
        let (mut rx_rate, mut tx_rate) = (0.0, 0.0);
        if let Some((t0, rx0, tx0)) = *sample {
            let dt = now.duration_since(t0).as_secs_f64().max(0.001);
            rx_rate = (rx.wrapping_sub(rx0) % (1u64 << 32)) as f64 / dt;
            tx_rate = (tx.wrapping_sub(tx0) % (1u64 << 32)) as f64 / dt;
        }
        *sample = Some((now, rx, tx));
        Ok(Rates {
            rx_rate,
            tx_rate,
            rx_total: rx,
            tx_total: tx,
        })
    }

    fn get_docsis(&self) -> Result<Docsis> {
        let js = self.data_lua("docInfo", &[])?;
        self.set_raw("DOCSIS", js.clone());
        Ok(parse::parse_docsis(js.get("data").unwrap_or(&js)))
    }

    fn get_hosts(&self) -> Result<Hosts> {
        let base = self.tr64_base();
        let hosts: Vec<Fields> = match self.call("Hosts:1", "X_AVM-DE_GetHostListPath", &[]) {
            // Die Box erzeugt die Liste erst auf Anfrage – bei vielen Geräten dauert das.
            Ok(f) if f.get("NewX_AVM-DE_HostListPath").is_some() => parse::items(
                &self
                    .request(
                        &(base.clone() + &f.s("NewX_AVM-DE_HostListPath")),
                        None,
                        &[],
                        Some(WEB_TIMEOUT),
                    )
                    .map_err(|e| context(e, "Geräteliste"))?,
            )?,
            Ok(_) | Err(FritzError::NotSupported(_)) => {
                let n = self
                    .call("Hosts:1", "GetHostNumberOfEntries", &[])?
                    .int0("NewHostNumberOfEntries");
                let mut v = Vec::new();
                for i in 0..n {
                    v.push(
                        self.call(
                            "Hosts:1",
                            "GetGenericHostEntry",
                            &[("NewIndex", i.to_string())],
                        )?
                        .strip_prefix("New"),
                    );
                }
                v
            }
            Err(e) => return Err(context(e, "Geräteliste")),
        };

        // WLAN: Zuordnung Gerät -> Funknetz über GetTotalAssociations/GetGenericAssociatedDeviceInfo.
        // Die Geräteliste (X_AVM-DE_GetWLANDeviceListPath) liefert nur Zusatzwerte.
        let mut wlans = Vec::new();
        let mut assoc: HashMap<String, parse::WlanDevice> = HashMap::new();
        let mut details: Vec<(String, Fields)> = Vec::new();
        let mut list_loaded = false;
        // Fehler im WLAN-Teil verhindern nicht die Anzeige der Geräteliste
        let mut wlan_errors: Vec<String> = Vec::new();
        for idx in 1..=4u32 {
            let svc = format!("WLANConfiguration:{idx}");
            if !self.has(&svc)? {
                continue;
            }
            let info = match self.try_call(&svc, "GetInfo") {
                Ok(i) => i,
                Err(e @ FritzError::Auth(_)) => return Err(e),
                Err(e) => {
                    wlan_errors.push(format!("{svc} GetInfo: {e}"));
                    continue;
                }
            };
            let band = parse::wlan_band(&info, idx);
            if !list_loaded {
                list_loaded = true;
                if let Ok(f) = self.call(&svc, "X_AVM-DE_GetWLANDeviceListPath", &[]) {
                    if let Some(p) = f.get("NewX_AVM-DE_WLANDeviceListPath") {
                        if let Ok(text) =
                            self.request(&(base.clone() + p), None, &[], Some(WEB_TIMEOUT))
                        {
                            for d in parse::items(&text).unwrap_or_default() {
                                let mac = d
                                    .pick(&["AssociatedDeviceMACAddress", "MACAddress"])
                                    .to_uppercase();
                                if !mac.is_empty() {
                                    details.push((mac, d));
                                }
                            }
                        }
                    }
                }
            }
            let total = match self.try_call(&svc, "GetTotalAssociations") {
                Ok(f) => f.int0("NewTotalAssociations").clamp(0, 128),
                Err(e) => {
                    wlan_errors.push(format!("{svc} GetTotalAssociations: {e}"));
                    0
                }
            };
            let mut members = Vec::new();
            for i in 0..total {
                match self.call(
                    &svc,
                    "GetGenericAssociatedDeviceInfo",
                    &[("NewAssociatedDeviceIndex", i.to_string())],
                ) {
                    Ok(d) => members.push(d.strip_prefix("New")),
                    Err(e) => {
                        if !e.is_not_supported() {
                            wlan_errors.push(format!("{svc} Gerät {i}: {e}"));
                        }
                        break;
                    }
                }
            }
            for d in &members {
                let mac = d
                    .pick(&["AssociatedDeviceMACAddress", "MACAddress"])
                    .to_uppercase();
                if mac.is_empty() {
                    continue;
                }
                let base_fields = details
                    .iter()
                    .find(|(m, _)| *m == mac)
                    .map(|(_, f)| f.clone())
                    .unwrap_or_default();
                let m = base_fields.merged(d);
                let b = parse::item_band(&m)
                    .map(String::from)
                    .unwrap_or(band.clone());
                assoc.insert(mac, parse::wlan_device(&m, Some(&b), &info.s("NewSSID")));
            }
            wlans.push(Wlan {
                index: idx,
                ssid: info.s("NewSSID"),
                band,
                enabled: info.get("NewEnable") == Some("1"),
                status: info.s("NewStatus"),
                channel: info.s("NewChannel"),
                standard: info.s("NewStandard"),
                clients: members.len(),
            });
        }
        // Fallback: Box kennt GetGenericAssociatedDeviceInfo nicht -> nur Geräteliste
        for (mac, d) in &details {
            assoc
                .entry(mac.clone())
                .or_insert_with(|| parse::wlan_device(d, parse::item_band(d), ""));
        }

        let mut out = Vec::new();
        for h in &hosts {
            let mac = h.s("MACAddress").to_uppercase();
            let iface = h.s("InterfaceType");
            let name = [h.s("X_AVM-DE_FriendlyName"), h.s("HostName"), mac.clone()]
                .into_iter()
                .find(|s| !s.is_empty())
                .unwrap_or_else(|| "Unbekannt".into());
            let mut dev = Host {
                name,
                ip: h.s("IPAddress"),
                active: h.get("Active") == Some("1"),
                kind: if iface.contains("802.11") || assoc.contains_key(&mac) {
                    "wlan"
                } else {
                    "lan"
                }
                .into(),
                port: h.int("X_AVM-DE_Port"),
                speed: h.int("X_AVM-DE_Speed"),
                guest: h.get("X_AVM-DE_Guest") == Some("1"),
                wan_access: h.s("X_AVM-DE_WANAccess"),
                update: h.get("X_AVM-DE_UpdateAvailable") == Some("1"),
                source: h.s("AddressSource"),
                iface,
                mac: mac.clone(),
                ..Default::default()
            };
            if let Some(w) = assoc.get(&mac) {
                dev.signal = w.signal;
                dev.wlan_speed = w.wlan_speed;
                dev.standard = w.standard.clone();
                dev.band = w.band.clone();
                dev.ssid = w.ssid.clone();
                dev.channel_width = w.channel_width.clone();
            }
            out.push(dev);
        }
        self.set_raw(
            "Geräte",
            json!({"hosts": hosts.iter().map(Fields::to_json).collect::<Vec<_>>(), "wlan": wlans,
                   "wlan_fehler": wlan_errors}),
        );
        Ok(Hosts { hosts: out, wlans })
    }

    fn get_events(&self) -> Result<Vec<Event>> {
        // 1. TR-064 X_AVM-DE_GetDeviceLogPath: offiziell, strukturiert mit Gruppe und ID
        match self.call("DeviceInfo:1", "X_AVM-DE_GetDeviceLogPath", &[]) {
            Ok(f) => {
                if let Some(path) = f.get("NewDeviceLogPath") {
                    match self.request(&(self.tr64_base() + path), None, &[], Some(WEB_TIMEOUT)) {
                        Ok(xml) => {
                            if let Ok(events) = parse::parse_log_xml(&xml) {
                                if !events.is_empty() {
                                    let sample: String = xml.chars().take(1500).collect();
                                    self.set_raw("Ereignisse", json!({"quelle": "TR-064 DeviceLogPath", "anzahl": events.len(), "beispiel": sample}));
                                    return Ok(events);
                                }
                            }
                        }
                        Err(e @ FritzError::Auth(_)) => return Err(e),
                        Err(_) => {}
                    }
                }
            }
            Err(e @ FritzError::Auth(_)) => return Err(e),
            Err(_) => {}
        }
        // 2. Weboberfläche, 3. TR-064 GetDeviceLog (Text ohne Kategorien)
        match self.data_lua("log", &[("filter", "all")]) {
            Ok(js) => {
                self.set_raw("Ereignisse", js.clone());
                let events = parse::parse_log(js.get("data").unwrap_or(&js));
                if !events.is_empty() {
                    return Ok(events);
                }
            }
            Err(e @ FritzError::Auth(_)) => return Err(e),
            Err(_) => {}
        }
        let r = self.call("DeviceInfo:1", "GetDeviceLog", &[])?;
        self.set_raw("Ereignisse", r.to_json());
        Ok(parse::parse_plain_log(&r.s("NewDeviceLog")))
    }

    fn get_system(&self) -> Result<System> {
        let keys = [
            ("temp", "cpu:status/StatTemperature"),
            ("cpu", "cpu:status/StatCPU"),
            ("freq", "cpu:status/StatCPUFrequency"),
            ("interval", "cpu:status/StatCurrentInterval"),
            ("ram_free", "cpu:status/StatRAMPhysFree"),
            ("ram_cache", "cpu:status/StatRAMCacheUsed"),
            ("ram_used", "cpu:status/StatRAMStrictlyUsed"),
        ];
        let js = self.query_lua(
            &keys
                .iter()
                .map(|(k, v)| (k.to_string(), v.to_string()))
                .collect::<Vec<_>>(),
        )?;
        let (storage, storage_log) = self.storage();
        let s = System {
            temp: parse::series(js.get("temp")),
            cpu: parse::series(js.get("cpu")),
            freq: parse::series(js.get("freq")),
            ram_free: parse::series(js.get("ram_free")),
            ram_cache: parse::series(js.get("ram_cache")),
            ram_used: parse::series(js.get("ram_used")),
            interval: js.get("interval").and_then(parse::to_int),
            storage,
        };
        self.set_raw(
            "System",
            json!({"query.lua": js, "speicher": s.storage, "speicher_versuche": storage_log}),
        );
        if s.temp.is_empty()
            && s.cpu.is_empty()
            && s.ram_used.is_empty()
            && s.ram_free.is_empty()
            && s.storage.is_empty()
        {
            return Err(FritzError::NotSupported(
                "Die FRITZ!Box liefert über query.lua keine Hardware-Werte.".into(),
            ));
        }
        Ok(s)
    }

    /// Onlinezähler: query.lua, dann data.lua (page=netCnt), dann bekannte /api/v0-Kandidaten.
    fn get_usage(&self) -> Result<Usage> {
        let mut tried = Map::new();
        match self.usage_query_lua() {
            Ok((js, data)) => {
                tried.insert("query.lua inetstat:status".into(), js);
                let mut r = parse::parse_netcnt(&data);
                if !r.periods.is_empty() {
                    r.source = "query.lua".into();
                    self.set_raw("Verbrauch", Value::Object(tried));
                    return Ok(r);
                }
            }
            Err(e @ FritzError::Auth(_)) => return Err(e),
            Err(e) => {
                tried.insert(
                    "query.lua inetstat:status".into(),
                    Value::String(e.to_string()),
                );
            }
        }
        match self.data_lua("netCnt", &[]) {
            Ok(js) => {
                let mut r = parse::parse_netcnt(js.get("data").unwrap_or(&js));
                tried.insert("data.lua?page=netCnt".into(), js);
                if !r.periods.is_empty() {
                    r.source = "data.lua?page=netCnt".into();
                    self.set_raw("Verbrauch", Value::Object(tried));
                    return Ok(r);
                }
            }
            Err(e @ FritzError::Auth(_)) => return Err(e),
            Err(e) => {
                tried.insert("data.lua?page=netCnt".into(), Value::String(e.to_string()));
            }
        }
        for path in parse::REST_USAGE_PATHS {
            match self.rest_get(path) {
                Ok(js) => {
                    let mut r = parse::parse_netcnt(&js);
                    tried.insert(format!("/api/v0/{path}"), js);
                    if !r.periods.is_empty() {
                        r.source = format!("/api/v0/{path}");
                        self.set_raw("Verbrauch", Value::Object(tried));
                        return Ok(r);
                    }
                }
                Err(e) => {
                    tried.insert(format!("/api/v0/{path}"), Value::String(e.to_string()));
                }
            }
        }
        self.set_raw("Verbrauch", Value::Object(tried));
        Err(FritzError::NotSupported(
            "Dein FRITZ!OS liefert den Onlinezähler nicht mehr über die bisher bekannten Schnittstellen \
             (FRITZ!OS 8.25 hat das umgestellt). Das Datenvolumen der laufenden Verbindung unten \
             funktioniert weiterhin. Details: Menü › Rohdaten anzeigen.".into()))
    }

    fn raw(&self) -> Value {
        Value::Object(self.raw.lock().unwrap().clone())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn adressen() {
        assert_eq!(
            FritzBox::new("http://fritz.box:8080/", "", "").tr64_base(),
            "http://fritz.box:49000"
        );
        assert_eq!(FritzBox::new("", "", "").host, "fritz.box");
        assert_eq!(
            FritzBox::new("[fd00::1]:80", "", "").tr64_base(),
            "http://[fd00::1]:49000"
        );
    }

    #[test]
    fn md5_antwort() {
        // Beispiel aus der AVM-Dokumentation zu login_sid.lua
        let b = FritzBox::new("x", "", "äbc");
        assert_eq!(
            b.challenge_response("1234567z"),
            "1234567z-9e224a41eeefa284df7bb0f26c2913e2"
        );
    }
}
