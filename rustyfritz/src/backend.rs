//! Gemeinsame Schnittstelle für die echte FRITZ!Box und den Demo-Modus.

use crate::model::*;

pub trait Backend: Send + Sync {
    /// Prüft Erreichbarkeit und Zugangsdaten, liefert den Modellnamen.
    fn connect(&self) -> Result<String>;
    fn get_connection(&self) -> Result<Connection>;
    fn get_docsis(&self) -> Result<Docsis>;
    fn get_hosts(&self) -> Result<Hosts>;
    fn get_events(&self) -> Result<Vec<Event>>;
    fn get_usage(&self) -> Result<Usage>;
    fn get_system(&self) -> Result<System>;
    fn get_rates(&self) -> Result<Rates>;
    /// Adressen aus Sicht des Internets (Standard: ipify.org)
    fn get_external(&self) -> Result<External> {
        Ok(crate::external::fetch())
    }
    /// Zuletzt empfangene Rohdaten je Bereich (Diagnose)
    fn raw(&self) -> serde_json::Value;
    fn is_demo(&self) -> bool {
        false
    }
}
