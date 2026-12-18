//! Kleine Helfer für IP-Adressen und Netze (ohne Zusatzpakete).

use std::net::IpAddr;

/// Adresse lesen, Zonen-Angabe („fe80::1%eth0“) ignorieren.
pub fn ip(value: &str) -> Option<IpAddr> {
    value.trim().split('%').next()?.parse().ok()
}

pub fn version(addr: &IpAddr) -> u8 {
    if addr.is_ipv4() {
        4
    } else {
        6
    }
}

fn bits(addr: &IpAddr) -> u128 {
    match addr {
        IpAddr::V4(a) => u32::from(*a) as u128,
        IpAddr::V6(a) => u128::from(*a),
    }
}

/// Netz „a.b.c.d/n“ bzw. „x::/n“ lesen (Hostbits werden ignoriert).
pub fn network(net: &str) -> Option<(IpAddr, u8)> {
    let (addr, len) = match net.split_once('/') {
        Some((a, l)) => (a, l.trim().parse::<u8>().ok()?),
        None => {
            let a = ip(net)?;
            return Some((a, if a.is_ipv4() { 32 } else { 128 }));
        }
    };
    let a = ip(addr)?;
    let max = if a.is_ipv4() { 32 } else { 128 };
    if len > max {
        return None;
    }
    Some((a, len))
}

pub fn in_network(addr: &IpAddr, net: &(IpAddr, u8)) -> bool {
    if addr.is_ipv4() != net.0.is_ipv4() {
        return false;
    }
    let width: u32 = if addr.is_ipv4() { 32 } else { 128 };
    let len = net.1 as u32;
    if len == 0 {
        return true;
    }
    let shift = width - len;
    (bits(addr) >> shift) == (bits(&net.0) >> shift)
}

pub fn in_net_str(addr: &IpAddr, net: &str) -> bool {
    network(net).map(|n| in_network(addr, &n)).unwrap_or(false)
}

/// Sortierschlüssel für Adressen (IPv4 vor IPv6, numerisch).
pub fn sort_key(value: &str) -> Option<(u8, u128)> {
    ip(value).map(|a| (version(&a), bits(&a)))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn netze() {
        let a = ip("100.64.1.2").unwrap();
        assert!(in_net_str(&a, "100.64.0.0/10"));
        assert!(!in_net_str(&a, "10.0.0.0/8"));
        let b = ip("2a13:1001::86:54:11:13").unwrap();
        assert!(in_net_str(&b, "2a13:1001::86:54:11:0/112"));
        assert!(in_net_str(
            &ip("2001:db8:1:5::3").unwrap(),
            "2001:db8:1::/56"
        ));
        assert!(!in_net_str(
            &ip("2001:db8:2::3").unwrap(),
            "2001:db8:1::/56"
        ));
        assert_eq!(ip("fe80::1%eth0").map(|a| version(&a)), Some(6));
    }
}
