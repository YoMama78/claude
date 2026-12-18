//! Einstellungen (~/.config/rustyfritz/config.json) und Passwort im Schlüsselbund.
//!
//! Gibt es noch keine eigene Konfiguration, übernimmt RustyFritz beim ersten Start die
//! Verbindungsdaten von FritzInfo (~/.config/fritzinfo/config.json und dessen
//! Schlüsselbund-Eintrag), damit man nicht alles neu eingeben muss.

use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::path::PathBuf;

const SCHEMA_NAME: &str = "io.github.rustyfritz.Password";
const FRITZINFO_SCHEMA: &str = "io.github.fritzinfo.Password";

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct Config {
    pub host: String,
    pub user: String,
    pub interval: i64,
    pub save_password: bool,
    pub theme: String,
    pub external_ip: bool,
}

impl Default for Config {
    fn default() -> Self {
        Config {
            host: "fritz.box".into(),
            user: String::new(),
            interval: 60,
            save_password: true,
            theme: "gruvbox".into(),
            external_ip: false,
        }
    }
}

fn config_dir(app: &str) -> PathBuf {
    gtk::glib::user_config_dir().join(app)
}

pub fn config_file() -> PathBuf {
    config_dir("rustyfritz").join("config.json")
}

fn fritzinfo_file() -> PathBuf {
    config_dir("fritzinfo").join("config.json")
}

pub fn exists() -> bool {
    config_file().exists()
}

/// true, wenn die Daten aus FritzInfo stammen (noch keine eigene Konfiguration).
pub fn imported_from_fritzinfo() -> bool {
    !exists() && fritzinfo_file().exists()
}

pub fn load() -> Config {
    let path = if exists() {
        config_file()
    } else {
        fritzinfo_file()
    };
    std::fs::read_to_string(path)
        .ok()
        .and_then(|t| serde_json::from_str(&t).ok())
        .unwrap_or_default()
}

pub fn save(cfg: &Config) {
    let path = config_file();
    if let Some(dir) = path.parent() {
        let _ = std::fs::create_dir_all(dir);
    }
    if let Ok(text) = serde_json::to_string_pretty(cfg) {
        let _ = std::fs::write(path, text);
    }
}

pub fn save_setting(f: impl FnOnce(&mut Config)) {
    let mut cfg = load();
    f(&mut cfg);
    save(&cfg);
}

// ------------------------------------------------------------ Schlüsselbund
fn schema(name: &str) -> libsecret::Schema {
    let mut attrs = HashMap::new();
    attrs.insert("host", libsecret::SchemaAttributeType::String);
    attrs.insert("user", libsecret::SchemaAttributeType::String);
    libsecret::Schema::new(name, libsecret::SchemaFlags::NONE, attrs)
}

fn attrs<'a>(host: &'a str, user: &'a str) -> HashMap<&'a str, &'a str> {
    HashMap::from([("host", host), ("user", user)])
}

fn lookup(schema_name: &str, host: &str, user: &str) -> Option<String> {
    libsecret::password_lookup_sync(
        Some(&schema(schema_name)),
        attrs(host, user),
        gtk::gio::Cancellable::NONE,
    )
    .ok()
    .flatten()
    .map(|s| s.to_string())
}

/// Passwort aus dem Schlüsselbund; fällt auf den Eintrag von FritzInfo zurück.
pub fn get_password(host: &str, user: &str) -> Option<String> {
    lookup(SCHEMA_NAME, host, user).or_else(|| lookup(FRITZINFO_SCHEMA, host, user))
}

pub fn store_password(host: &str, user: &str, password: &str) -> bool {
    let label = format!(
        "RustyFritz – {}@{host}",
        if user.is_empty() { "FRITZ!Box" } else { user }
    );
    libsecret::password_store_sync(
        Some(&schema(SCHEMA_NAME)),
        attrs(host, user),
        Some(libsecret::COLLECTION_DEFAULT),
        &label,
        password,
        gtk::gio::Cancellable::NONE,
    )
    .is_ok()
}

pub fn clear_password(host: &str, user: &str) {
    let _ = libsecret::password_clear_sync(
        Some(&schema(SCHEMA_NAME)),
        attrs(host, user),
        gtk::gio::Cancellable::NONE,
    );
}
