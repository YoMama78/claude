//! HTTP-Zugriff auf die FRITZ!Box: einfache Anfragen, Formulare und Digest-Auth (TR-064).

use crate::model::{FritzError, Result};
use md5::{Digest, Md5};
use regex::Regex;
use std::sync::{LazyLock, Mutex};
use std::time::Duration;

/// application/x-www-form-urlencoded wie Pythons urllib.parse.urlencode
pub fn urlencode(pairs: &[(&str, &str)]) -> String {
    fn enc(s: &str) -> String {
        let mut out = String::new();
        for b in s.bytes() {
            match b {
                b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'_' | b'.' | b'-' | b'~' => {
                    out.push(b as char)
                }
                b' ' => out.push('+'),
                _ => out.push_str(&format!("%{b:02X}")),
            }
        }
        out
    }
    pairs
        .iter()
        .map(|(k, v)| format!("{}={}", enc(k), enc(v)))
        .collect::<Vec<_>>()
        .join("&")
}

pub fn md5_hex(data: &[u8]) -> String {
    hex::encode(Md5::digest(data))
}

#[derive(Debug, Clone)]
struct Challenge {
    realm: String,
    nonce: String,
    qop: Option<String>,
    opaque: Option<String>,
    algorithm: Option<String>,
    nc: u32,
}

static PARAM: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"(\w+)\s*=\s*(?:"([^"]*)"|([^,\s]+))"#).unwrap());

fn parse_challenge(header: &str) -> Option<Challenge> {
    let rest = header
        .trim()
        .strip_prefix("Digest")
        .or_else(|| header.trim().strip_prefix("digest"))?;
    let mut c = Challenge {
        realm: String::new(),
        nonce: String::new(),
        qop: None,
        opaque: None,
        algorithm: None,
        nc: 0,
    };
    for cap in PARAM.captures_iter(rest) {
        let val = cap
            .get(2)
            .or(cap.get(3))
            .map(|m| m.as_str().to_string())
            .unwrap_or_default();
        match cap[1].to_lowercase().as_str() {
            "realm" => c.realm = val,
            "nonce" => c.nonce = val,
            "qop" => c.qop = Some(val),
            "opaque" => c.opaque = Some(val),
            "algorithm" => c.algorithm = Some(val),
            _ => {}
        }
    }
    (!c.nonce.is_empty()).then_some(c)
}

pub struct Response {
    pub status: u16,
    pub body: String,
    pub www_auth: Option<String>,
}

/// Ein HTTP-Client je FRITZ!Box. Digest-Zugangsdaten gelten nur für URLs mit `digest_base`.
pub struct Client {
    agent: ureq::Agent,
    challenge: Mutex<Option<Challenge>>,
}

impl Client {
    pub fn new() -> Self {
        let agent: ureq::Agent = ureq::Agent::config_builder()
            .http_status_as_error(false)
            .proxy(None) // LAN-Gerät: nie über einen Proxy
            // Keine Verbindungen wiederverwenden (wie FritzInfo): Die TR-064-Schnittstelle der
            // Box schließt Keep-alive-Verbindungen teils stillschweigend, eine wiederverwendete
            // Verbindung wartet dann bis zur Zeitüberschreitung.
            .max_idle_connections(0)
            .max_idle_connections_per_host(0)
            .user_agent("RustyFritz")
            .build()
            .into();
        Client {
            agent,
            challenge: Mutex::new(None),
        }
    }

    fn send(
        &self,
        method: &str,
        url: &str,
        body: Option<&[u8]>,
        headers: &[(&str, String)],
        timeout: f64,
        host: &str,
    ) -> Result<Response> {
        // Wie Pythons Socket-Timeout: Grenze je Verbindungsaufbau und je Lese-/Schreibvorgang,
        // nicht für die ganze Anfrage – die Box erzeugt große Listen (Geräte, Ereignisse)
        // mitunter langsam. Die Gesamtgrenze ist nur ein Sicherheitsnetz.
        let t = Some(Duration::from_secs_f64(timeout));
        let total = Some(Duration::from_secs_f64((timeout * 6.0).max(120.0)));
        let res = if method == "POST" {
            let mut req = self
                .agent
                .post(url)
                .config()
                .timeout_global(total)
                .timeout_connect(t)
                .timeout_per_read(t)
                .timeout_per_write(t)
                .build();
            for (k, v) in headers {
                req = req.header(*k, v);
            }
            req.send(body.unwrap_or(&[]))
        } else {
            let mut req = self
                .agent
                .get(url)
                .config()
                .timeout_global(total)
                .timeout_connect(t)
                .timeout_per_read(t)
                .timeout_per_write(t)
                .build();
            for (k, v) in headers {
                req = req.header(*k, v);
            }
            req.call()
        };
        match res {
            Ok(mut resp) => {
                let status = resp.status().as_u16();
                let www_auth = resp
                    .headers()
                    .get("www-authenticate")
                    .and_then(|v| v.to_str().ok())
                    .map(String::from);
                let bytes = resp
                    .body_mut()
                    .with_config()
                    .limit(64 * 1024 * 1024)
                    .read_to_vec()
                    .map_err(|e| map_err(e, host, timeout))?;
                Ok(Response {
                    status,
                    body: String::from_utf8_lossy(&bytes).into_owned(),
                    www_auth,
                })
            }
            Err(e) => Err(map_err(e, host, timeout)),
        }
    }

    fn authorization(
        &self,
        c: &mut Challenge,
        method: &str,
        url: &str,
        user: &str,
        password: &str,
    ) -> String {
        let uri = url
            .splitn(4, '/')
            .nth(3)
            .map(|p| format!("/{p}"))
            .unwrap_or_else(|| "/".into());
        c.nc += 1;
        let nc = format!("{:08x}", c.nc);
        let cnonce = md5_hex(format!("{}{:?}", c.nc, std::time::SystemTime::now()).as_bytes())
            [..16]
            .to_string();
        let ha1 = md5_hex(format!("{user}:{}:{password}", c.realm).as_bytes());
        let ha2 = md5_hex(format!("{method}:{uri}").as_bytes());
        let qop = c.qop.as_ref().map(|q| {
            if q.split(',').any(|x| x.trim() == "auth") {
                "auth".to_string()
            } else {
                q.clone()
            }
        });
        let response = match &qop {
            Some(q) => md5_hex(format!("{ha1}:{}:{nc}:{cnonce}:{q}:{ha2}", c.nonce).as_bytes()),
            None => md5_hex(format!("{ha1}:{}:{ha2}", c.nonce).as_bytes()),
        };
        let mut h = format!(
            r#"Digest username="{user}", realm="{}", nonce="{}", uri="{uri}", response="{response}""#,
            c.realm, c.nonce
        );
        if let Some(a) = &c.algorithm {
            h.push_str(&format!(", algorithm={a}"));
        }
        if let Some(o) = &c.opaque {
            h.push_str(&format!(r#", opaque="{o}""#));
        }
        if let Some(q) = &qop {
            h.push_str(&format!(r#", qop={q}, nc={nc}, cnonce="{cnonce}""#));
        }
        h
    }

    /// Anfrage; mit `auth` = Some((user, pw)) wird bei 401 per Digest angemeldet.
    pub fn request(
        &self,
        url: &str,
        body: Option<&[u8]>,
        headers: &[(&str, String)],
        timeout: f64,
        auth: Option<(&str, &str)>,
        host: &str,
    ) -> Result<String> {
        let method = if body.is_some() { "POST" } else { "GET" };
        let mut hdrs: Vec<(&str, String)> = headers.to_vec();
        // Bekannte Challenge gleich mitschicken (spart eine Runde)
        if let Some((user, pw)) = auth {
            if let Some(c) = self.challenge.lock().unwrap().as_mut() {
                hdrs.push((
                    "Authorization",
                    self.authorization(c, method, url, user, pw),
                ));
            }
        }
        let mut resp = self.send(method, url, body, &hdrs, timeout, host)?;
        if resp.status == 401 {
            if let (Some((user, pw)), Some(c)) =
                (auth, resp.www_auth.as_deref().and_then(parse_challenge))
            {
                let mut c = c;
                let header = self.authorization(&mut c, method, url, user, pw);
                *self.challenge.lock().unwrap() = Some(c);
                let mut hdrs: Vec<(&str, String)> = headers.to_vec();
                hdrs.push(("Authorization", header));
                resp = self.send(method, url, body, &hdrs, timeout, host)?;
            }
        }
        check(resp, url)
    }
}

fn check(resp: Response, url: &str) -> Result<String> {
    match resp.status {
        200..=299 => Ok(resp.body),
        401 => Err(FritzError::Auth(
            "Benutzername oder Passwort ist falsch.".into(),
        )),
        500 if resp.body.contains("UPnPError") => {
            static CODE: LazyLock<Regex> =
                LazyLock::new(|| Regex::new(r"<errorCode>(\d+)</errorCode>").unwrap());
            static DESC: LazyLock<Regex> = LazyLock::new(|| {
                Regex::new(r"<errorDescription>([^<]*)</errorDescription>").unwrap()
            });
            let code: u32 = CODE
                .captures(&resp.body)
                .and_then(|c| c[1].parse().ok())
                .unwrap_or(0);
            let desc = DESC
                .captures(&resp.body)
                .map(|c| c[1].to_string())
                .unwrap_or_else(|| "Unbekannter Fehler".into());
            Err(match code {
                401 | 602 => FritzError::NotSupported(format!("Aktion nicht verfügbar ({desc})")),
                606 => FritzError::Auth(
                    "Dem Benutzer fehlt die nötige Berechtigung („FRITZ!Box Einstellungen“)."
                        .into(),
                ),
                _ => FritzError::General(format!("TR-064-Fehler {code}: {desc}")),
            })
        }
        code => Err(FritzError::General(format!("HTTP-Fehler {code} bei {url}"))),
    }
}

fn map_err(e: ureq::Error, host: &str, timeout: f64) -> FritzError {
    match e {
        ureq::Error::Timeout(_) => FritzError::Timeout(format!(
            "Keine Antwort von „{host}“ innerhalb von {timeout:.0} s."
        )),
        ureq::Error::Io(io)
            if io.kind() == std::io::ErrorKind::TimedOut
                || io.kind() == std::io::ErrorKind::WouldBlock =>
        {
            FritzError::Timeout(format!(
                "Keine Antwort von „{host}“ innerhalb von {timeout:.0} s."
            ))
        }
        other => FritzError::General(format!(
            "FRITZ!Box unter „{host}“ nicht erreichbar: {other}"
        )),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn kodierung() {
        assert_eq!(
            urlencode(&[("a b", "x/y:z"), ("ü", "&")]),
            "a+b=x%2Fy%3Az&%C3%BC=%26"
        );
    }

    #[test]
    fn challenge() {
        let c = parse_challenge(r#"Digest realm="F!Box SOAP-Auth", nonce="4B0B4C5DDEADBEEF", algorithm=MD5, qop="auth""#).unwrap();
        assert_eq!(c.realm, "F!Box SOAP-Auth");
        assert_eq!(c.qop.as_deref(), Some("auth"));
        assert_eq!(c.algorithm.as_deref(), Some("MD5"));
    }
}
